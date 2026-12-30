import ssl
import time

from django import forms
from django.conf import settings
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.crypto import salted_hmac
from django.utils.translation import get_language
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from ldap3 import BASE, NONE, Connection, Server, Tls
from ldap3.core.exceptions import LDAPException
from ldap3.utils.dn import escape_rdn

from .models import ClubDocumentsPage, ClubProfile, MemberIdentity, PortalEvent


def identities():
    return MemberIdentity.objects.filter(issuer=settings.MEMBER_SCIM_ISSUER, active=True)


def current(request):
    key = request.session.get("portal_id")
    if not key or request.session.get("portal_until", 0) <= time.time():
        return None
    member = identities().filter(pk=key, access_version=request.session.get("portal_version")).first()
    if not member:
        return None
    profile = getattr(member, "clubprofile", None)
    if profile:
        return member if profile.enabled and not profile.departed else None
    return member if member.uid in settings.CLUB_BOARD_UIDS else None


@sensitive_variables()
def verify(member, password):
    if not password or not settings.CLUB_LDAP_HOST or not settings.CLUB_LDAP_BASE:
        return False
    dn = f"cn={escape_rdn(member.username)},ou=users,{settings.CLUB_LDAP_BASE}"
    try:
        tls = Tls(validate=ssl.CERT_REQUIRED, ca_certs_file=settings.CLUB_LDAP_CA)
        server = Server(settings.CLUB_LDAP_HOST, port=settings.CLUB_LDAP_PORT,
                        use_ssl=True, tls=tls, connect_timeout=5, get_info=NONE)
        with Connection(server, user=dn, password=password, auto_referrals=False,
                        receive_timeout=5, raise_exceptions=True, auto_bind=True) as conn:
            return (conn.bound and conn.search(dn, "(objectClass=*)", BASE, attributes=["uid"])
                    and len(conn.entries) == 1 and conn.entries[0].uid.value == member.uid)
    except (LDAPException, OSError, ValueError):
        return False


@sensitive_post_parameters("password")
@never_cache
@csrf_protect
def portal(request, section="home"):
    if not settings.CLUB_PORTAL:
        raise Http404
    response = dispatch(request, section)
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def signin(request):
    name = request.POST.get("username", "").strip()[:150]
    key = "portal:" + salted_hmac("login", name.casefold()).hexdigest()
    cache.add(key, 0, timeout=900)
    if cache.incr(key) > 10:
        return False
    member = identities().filter(username__iexact=name).first()
    if not member or not verify(member, request.POST.get("password", "")):
        return False
    request.session.cycle_key()
    request.session.update(dict(portal_id=str(member.pk), portal_version=member.access_version,
                           portal_until=time.time() + 28800))
    if not current(request):
        signout(request)
        return False
    cache.delete(key)
    return True


def signout(request):
    for key in ("portal_id", "portal_version", "portal_until", "club_documents", "club_documents_email"):
        request.session.pop(key, None)
    request.session.pop("directory_result", None)
    request.session.cycle_key()


class Admission(forms.ModelForm):
    class Meta:
        model = ClubProfile
        fields = ["identity", "number", "name", "callsign"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        field = self.fields["identity"]
        field.label_from_instance = lambda obj: obj.username
        from .models import AdmissionRequest
        reserved = AdmissionRequest.objects.filter(state="waiting").values("uid")
        field.queryset = identities().filter(clubprofile=None).exclude(uid__in=reserved).order_by("username")

    def clean_number(self):
        from .models import AdmissionRequest
        number = self.cleaned_data["number"]
        if AdmissionRequest.objects.filter(number=number).exists():
            raise forms.ValidationError("N.º reservado")
        return number


@transaction.atomic
def toggle(actor, pk):
    profile = get_object_or_404(ClubProfile.objects.select_for_update(),
                                pk=pk, identity__issuer=settings.MEMBER_SCIM_ISSUER)
    if profile.departed or profile.identity.uid in settings.CLUB_BOARD_UIDS:
        return HttpResponseForbidden()
    identity = MemberIdentity.objects.select_for_update().get(pk=profile.identity_id)
    identity.access_version += 1
    identity.save(update_fields=["access_version"])
    profile.enabled = not profile.enabled
    profile.save(update_fields=["enabled"])
    PortalEvent.objects.create(actor=actor, subject=profile, action="enable" if profile.enabled else "suspend")
    return redirect("portal_section", section="board")


def dispatch(request, section):
    from .portal_labels import labels

    if section not in ("home", "profile", "documents", "board", "directory", "applications", "record"):
        raise Http404
    post = request.method == "POST"
    data = request.POST if post else None
    text = labels()
    ctx = {"t": text, "section": section, "password_url": settings.CLUB_PASSWORD_URL}
    template = "members/portal.html"
    if post and "logout" in data:
        signout(request)
        return redirect("portal")
    member = current(request)
    if not member:
        if post and signin(request):
            return redirect(request.path)
        return render(request, template, {**ctx, "failed": post})

    profile = getattr(member, "clubprofile", None)
    board = member.uid in settings.CLUB_BOARD_UIDS
    ctx.update(member=member, profile=profile, board=board)
    ctx["directory_enabled"] = settings.CLUB_DIRECTORY_ENABLED
    from .profiles import record, status
    population = ClubProfile.objects.filter(identity__issuer=settings.MEMBER_SCIM_ISSUER)
    if board:
        ctx["reviews"] = population.filter(profilechange__isnull=False).count()
        ctx["total"] = population.filter(departed=None, enabled=True, identity__active=True).count()
        ctx["former"] = population.exclude(departed=None).count()
    if section in ("profile", "record"):
        response = record(request, member, ctx, section == "record")
        if response is not None:
            return response
    elif section == "applications":
        if not board or not settings.CLUB_DIRECTORY_ENABLED:
            return HttpResponseForbidden()
        from .admissions import requests_view
        response = requests_view(request, member, ctx)
        if response is not None:
            return response
    elif section == "directory":
        if not board or not settings.CLUB_DIRECTORY_ENABLED:
            return HttpResponseForbidden()
        from .directory import directory
        response = directory(request, member, ctx)
        if response is not None:
            return response
    elif section == "board":
        if not board:
            return HttpResponseForbidden()
        if post and "toggle" in data:
            return toggle(member, data.get("toggle") if data.get("toggle", "").isdigit() else 0)
        form = Admission(data)
        if post and form.is_valid():
            try:
                with transaction.atomic():
                    created = form.save()
                    PortalEvent.objects.create(actor=member, subject=created, action="admit")
                return redirect(request.path)
            except IntegrityError:
                form.add_error(None, text["conflict"])
        q = request.GET.get("q", "").strip()[:100]
        rows = ClubProfile.objects.select_related("identity").filter(
            identity__issuer=settings.MEMBER_SCIM_ISSUER).order_by("number")
        filters = {
            "requested": Q(profilechange__isnull=False),
            "left": Q(departed__isnull=False),
            "active": Q(departed=None, enabled=True, identity__active=True),
            "suspended": Q(departed=None) & (Q(enabled=False) | Q(identity__active=False)),
        }
        selected = request.GET.get("filter", "")
        if selected in filters:
            rows = rows.filter(filters[selected])
        if q:
            search = Q(name__icontains=q) | Q(callsign__icontains=q) | Q(identity__username__icontains=q)
            if q.isdecimal() and len(q) <= 9:
                search |= Q(number=int(q))
            rows = rows.filter(search)
        ctx.update(filters=[(key, text[key]) for key in filters], selected=selected)
        rows = rows.select_related("profilechange")
        ctx.update(rows=Paginator(rows, 25).get_page(request.GET.get("p")), q=q,
                   form=form, protected=settings.CLUB_BOARD_UIDS)
        for row in ctx["rows"]:
            row.status_label = status(row, text)
    elif section == "documents" and profile:
        pages = ClubDocumentsPage.objects.live().public().exclude(live_revision=None)
        page = pages.filter(locale__language_code=get_language()).first() or pages.first()
        if page:
            published = page.live_revision.as_object()
            ctx.update(source=page, intro=published.intro, documents=published.private_documents.all())
    if "form" in ctx:
        for key, field in ctx["form"].fields.items():
            field.label = text[key]
            field.widget.attrs["class"] = "form-control"
    return render(request, template, ctx)
