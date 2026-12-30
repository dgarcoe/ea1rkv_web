"""Template tags for site navigation."""

from django import template
from django.utils.translation import get_language, override

from wagtail.models import Page, Site

register = template.Library()


@register.simple_tag(takes_context=True)
def get_site_root(context):
    """Return the site root page for the current site."""
    site = Site.find_for_request(context["request"])
    if site is None:
        return None
    root = site.root_page
    translated = root.get_translations(inclusive=True).live().public().filter(
        locale__language_code=get_language()
    ).first()
    return translated or root


@register.inclusion_tag("includes/main_menu.html", takes_context=True)
def main_menu(context, parent=None, calling_page=None):
    """Render the main navigation menu."""
    if parent is None:
        parent = get_site_root(context)

    if parent is None:
        return {"menuitems": [], "request": context["request"]}
    menuitems = list(parent.get_children().live().public().in_menu())

    # Translation trees have independent path order. Use the site's primary
    # locale as the shared ordering reference, matching pages by translation_key.
    # Keep visibility checks on the translated pages, not the source pages.
    site = Site.find_for_request(context["request"])
    reference_parent = None
    if site is not None:
        reference_parent = parent.get_translations(inclusive=True).filter(
            locale_id=site.root_page.locale_id
        ).first()
    if reference_parent is not None:
        positions = {
            key: position
            for position, key in enumerate(
                reference_parent.get_children().order_by("path").values_list(
                    "translation_key", flat=True
                )
            )
        }
        menuitems.sort(key=lambda item: (
            positions.get(item.translation_key, len(positions)),
            str(item.translation_key),
        ))

    from django.conf import settings
    portal_label = ""
    if settings.CLUB_PORTAL:
        from ea1rkv.apps.members.models import ClubDocumentsPage
        from ea1rkv.apps.members.portal_labels import labels
        portal_label = labels()["title"]
        menuitems = [item for item in menuitems if item.specific_class != ClubDocumentsPage]

    for menuitem in menuitems:
        menuitem.active = (
            isinstance(calling_page, Page)
            and calling_page.url_path.startswith(menuitem.url_path)
        )

    return {
        "calling_page": calling_page,
        "menuitems": menuitems, "portal_label": portal_label,
        "request": context["request"],
    }


@register.inclusion_tag("includes/breadcrumbs.html", takes_context=True)
def breadcrumbs(context, calling_page=None):
    """Render breadcrumb navigation."""
    if calling_page is None:
        return {"ancestors": [], "request": context["request"]}

    site_root = get_site_root(context)
    ancestors = (
        Page.objects.ancestor_of(calling_page, inclusive=True)
        .descendant_of(site_root)
        .live()
    )

    return {
        "ancestors": ancestors,
        "request": context["request"],
    }



@register.inclusion_tag("includes/language_switcher.html", takes_context=True)
def language_switcher(context):
    page = context.get("page")
    options = []
    translations = {}
    if page:
        translations = {
            item.locale.language_code: item
            for item in page.get_translations(inclusive=True).live().public().select_related("locale")
        }
    for code, label in (("gl", "Galego"), ("es", "Español"), ("en", "English")):
        target = translations.get(code)
        url = None
        if target:
            with override(code):
                url = target.get_url(context["request"])
        elif getattr(context["request"].resolver_match, "url_name", "") in ("portal", "portal_section"):
            from django.urls import reverse
            match = context["request"].resolver_match
            with override(code):
                url = reverse(match.url_name, kwargs=match.kwargs)
                if match.kwargs.get("section") == "record":
                    key = context["request"].GET.get("id", "")
                    if key.isdecimal():
                        url += "?id=" + key
        elif not page and getattr(context.get("request"), "resolver_match", None) and context["request"].resolver_match.url_name in ("membership_apply", "membership_thanks"):
            from django.urls import reverse
            with override(code):
                url = reverse("membership_apply")
        options.append({"code": code, "label": label, "url": url,
                        "active": code == get_language()})
    return {"options": options}


@register.simple_tag
def home_label():
    return {"gl": "Inicio", "es": "Inicio", "en": "Home"}.get(get_language(), "Inicio")


@register.simple_tag(takes_context=True)
def membership_button(context):
    from ea1rkv.apps.members.applications import MembershipSettings

    code = (get_language() or "es").split("-")[0]
    config = MembershipSettings.for_request(context["request"])
    return getattr(config, f"join_label_{code}", "Asóciate")
