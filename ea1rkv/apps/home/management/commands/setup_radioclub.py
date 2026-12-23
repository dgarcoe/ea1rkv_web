"""Create the initial public pages without replacing editorial content."""

import re

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from wagtail.models import Locale, Page, Site

from ea1rkv.apps.base.models import RadioclubSettings
from ea1rkv.apps.blog.models import BlogIndexPage
from ea1rkv.apps.events.models import EventIndexPage
from ea1rkv.apps.club.models import CallsignsPage, ResourcesPage, ServicesPage
from ea1rkv.apps.home.default_content import CLUB_DESCRIPTION
from ea1rkv.apps.home.models import HomePage
from ea1rkv.apps.members.models import ClubDocumentsPage


class Command(BaseCommand):
    help = "Prepara Inicio, Blog, Servicios e Indicativos especiales sin sobrescribir contenido."

    @transaction.atomic
    def handle(self, *args, **options):
        site = Site.objects.filter(is_default_site=True).first()
        if site is None:
            raise CommandError("Configura primero un sitio predeterminado en Wagtail.")
        home = HomePage.objects.filter(pk=site.root_page_id).first()
        if home is None:
            starter = site.root_page
            if (
                starter.specific_class is not Page
                or starter.slug != "home"
                or starter.get_children().exists()
                or HomePage.objects.exists()
            ):
                raise CommandError(
                    "El sitio ya tiene contenido. Selecciona su HomePage como raíz "
                    "en Ajustes > Sitios y vuelve a ejecutar este comando."
                )
            locale, _ = Locale.objects.get_or_create(language_code="es")
            root = Page.get_first_root_node()
            slug = "inicio"
            if root.get_children().filter(slug=slug).exists():
                raise CommandError(
                    "Ya existe una página con slug inicio; revísala en Wagtail."
                )
            home = root.add_child(
                instance=HomePage(
                    title="Inicio",
                    slug=slug,
                    locale=locale,
                    hero_title="EA1RKV",
                    hero_subtitle="Unión de Radioafeccionados de Vigo-Val Miñor",
                    about_title="La radio nos reúne",
                    content=CLUB_DESCRIPTION,
                    search_description="Conoce EA1RKV, la Unión de Radioafeccionados de Vigo-Val Miñor, y sigue nuestro blog de radioafición.",
                )
            )
            home.save_revision().publish()
            site.root_page = home
            site.site_name = "EA1RKV · Vigo-Val Miñor"
            site.save()
        blog = BlogIndexPage.objects.child_of(home).first()
        if blog is None:
            if (
                home.get_children().filter(slug="blog").exists()
                or BlogIndexPage.objects.exists()
            ):
                raise CommandError(
                    "Ya existe otro blog o una página con slug blog. Revísala en Wagtail."
                )
            blog = home.add_child(
                instance=BlogIndexPage(
                    title="Blog",
                    slug="blog",
                    locale=home.locale,
                    show_in_menus=True,
                    intro="Noticias del radioclub, experiencias en las ondas y artículos de radioafición.",
                    search_description="Noticias y artículos de radioafición de EA1RKV.",
                )
            )
            blog.save_revision().publish()
        for model, title, slug, intro in (
            (
                ClubDocumentsPage,
                "Documentación para socios",
                "documentacion-socios",
                "<p>Documentación interna del radioclub. Aquí encontrarás actas y otros documentos para socios.</p>",
            ),
            (
                EventIndexPage,
                "Agenda",
                "agenda",
                "Actividades, concursos, talleres y encuentros de EA1RKV en Vigo y Val Miñor.",
            ),
            (
                ServicesPage,
                "Servicios",
                "servicios",
                "<p>Repetidores, frecuencias, equipos y otros recursos del radioclub. Consulta la ficha de cada recurso para conocer sus datos y condiciones de uso.</p>",
            ),
            (
                CallsignsPage,
                "Indicativos especiales",
                "indicativos-especiales",
                "<p>Información, fechas y fotografías de las actividades con indicativos especiales del radioclub.</p>",
            ),
        ):
            if not model.objects.child_of(home).exists():
                if home.get_children().filter(slug=slug).exists():
                    raise CommandError(
                        f"Ya existe una página con slug {slug}. Revísala antes de crear la sección."
                    )
                section = home.add_child(
                    instance=model(
                        title=title,
                        slug=slug,
                        locale=home.locale,
                        intro=intro,
                        show_in_menus=True,
                    )
                )
                section.save_revision().publish()
        agenda = EventIndexPage.objects.child_of(home).first()
        for translated_home in home.get_translations().specific():
            code = translated_home.locale.language_code
            if code not in {"gl", "en"}:
                continue
            if EventIndexPage.objects.child_of(translated_home).exists():
                continue
            slug = "agenda" if code == "gl" else "events"
            if translated_home.get_children().filter(slug=slug).exists():
                self.stdout.write(self.style.WARNING(f"No se creó la Agenda en {code}: el slug {slug} ya existe."))
                continue
            translated = translated_home.add_child(instance=EventIndexPage(
                title="Axenda" if code == "gl" else "Events",
                slug=slug, locale=translated_home.locale,
                translation_key=agenda.translation_key, show_in_menus=True,
                intro=("Actividades, concursos, obradoiros e encontros de EA1RKV en Vigo e Val Miñor."
                       if code == "gl" else "EA1RKV activities, contests, workshops and gatherings in Vigo and Val Miñor."),
            ))
            translated.save_revision().publish()
        # Set the initial position only; respect later editorial changes.
        resources = ResourcesPage.objects.child_of(home).first()
        for root in [home, *home.get_translations().specific()]:
            code = root.locale.language_code
            if code not in {"es", "gl", "en"} or ResourcesPage.objects.child_of(root).exists():
                continue
            if root.pk != home.pk and not resources:
                continue
            slug = "resources" if code == "en" else "recursos"
            if root.get_children().filter(slug=slug).exists():
                self.stdout.write(self.style.WARNING(f"No se creó Recursos en {code}: ya existe {slug}."))
                continue
            intro = {
                "es": "Aquí reunimos guías, documentos y enlaces útiles para practicar la radioafición en Vigo y Val Miñor.",
                "gl": "Aquí reunimos guías, documentos e ligazóns útiles para practicar a radioafección en Vigo e no Val Miñor.",
                "en": "Here you’ll find guides, documents and useful links for amateur radio in Vigo and Val Miñor.",
            }[code]
            page = ResourcesPage(title="Resources" if code == "en" else "Recursos",
                                 slug=slug, locale=root.locale, show_in_menus=True,
                                 content=f"<p>{intro}</p>")
            if resources:
                page.translation_key = resources.translation_key
            root.add_child(instance=page)
            page.save_revision().publish()
            if root.pk == home.pk:
                resources = page
            anchor = root.get_children().filter(title__iexact="Eventos y diplomas").first()
            anchor = anchor or CallsignsPage.objects.child_of(root).first()
            if anchor and page.get_prev_sibling() != anchor:
                page.move(anchor, pos="right")
        hostname = settings.WAGTAIL_SITE_HOSTNAME.strip().lower()
        if hostname:
            if not re.fullmatch(r"[a-z0-9.-]+", hostname):
                raise CommandError(
                    "WAGTAIL_SITE_HOSTNAME debe contener sólo el dominio."
                )
            try:
                port = int(settings.WAGTAIL_SITE_PORT)
            except ValueError as error:
                raise CommandError("WAGTAIL_SITE_PORT debe ser un número.") from error
            if not 1 <= port <= 65535:
                raise CommandError("WAGTAIL_SITE_PORT está fuera de rango.")
            site.hostname = hostname
            site.port = port
            site.site_name = "EA1RKV · Vigo-Val Miñor"
            site.save(update_fields=["hostname", "port", "site_name"])
        RadioclubSettings.objects.get_or_create(site=site)
        # Backfill language copies for events that were published before the
        # automatic publication integration was installed.
        from ea1rkv.apps.events.models import EventPage
        from ea1rkv.apps.events.translation import replicate_event_translations

        for event in EventPage.objects.filter(
            locale_id=site.root_page.locale_id, live=True
        ):
            replicate_event_translations(event)
        self.stdout.write(
            self.style.SUCCESS(
                "Inicio, Blog, Servicios e Indicativos especiales preparados. Edita los contenidos desde /admin/."
            )
        )
