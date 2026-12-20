from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from wagtail.models import Locale, Site

from .models import CallsignsPage, ResourcesPage


class ResourcesTests(TestCase):
    def test_setup_order_translations_and_preserved_edits(self):
        call_command("setup_radioclub", stdout=StringIO())
        home = Site.objects.get(is_default_site=True).root_page.specific
        page = ResourcesPage.objects.child_of(home).get()
        self.assertEqual(page.get_prev_sibling().pk, CallsignsPage.objects.child_of(home).get().pk)
        self.assertContains(self.client.get(page.url), "Aquí reunimos")
        for code in ("gl", "en"):
            locale = Locale.objects.get_or_create(language_code=code)[0]
            if not home.has_translation(locale):
                home.copy_for_translation(locale).save_revision().publish()
        page.content = "<p>Texto editado</p>"
        page.save_revision().publish()
        call_command("setup_radioclub", stdout=StringIO())
        call_command("setup_radioclub", stdout=StringIO())
        self.assertEqual(ResourcesPage.objects.filter(translation_key=page.translation_key,
                                                   live=True, show_in_menus=True).count(), 3)
        self.assertContains(self.client.get(page.url), "Texto editado")

    def test_library(self):
        from django.core.exceptions import ValidationError
        from django.contrib.auth import get_user_model
        from django.urls import reverse
        from .models import Resource, ResourceTopic
        from .resource_library import library_context
        call_command("setup_radioclub", stdout=StringIO())
        page = ResourcesPage.objects.get(locale__language_code="es")
        item = Resource(title="Guía", title_gl="Guía galega", description="Comentario",
                        kind="web", visible=True, source="Autor", source_url="https://example.org/")
        with self.assertRaises(ValidationError):
            item.full_clean()
        item.url = "https://example.org/guia"
        item.full_clean()
        item.save()
        item.topics.set(ResourceTopic.objects.filter(name__in=["Antenas", "CW"]))
        Resource.objects.create(title="Oculto", kind="web", url=item.url)
        Resource.objects.create(title="Destacado primero", kind="tool", url=item.url,
                                featured=True, visible=True, position=500)
        response = self.client.get(page.url)
        self.assertNotContains(response, "Oculto")
        self.assertContains(response, "Autor")
        self.assertContains(response, "Antenas")
        self.assertContains(response, "resources.js")
        gl = library_context("gl")["resources"]
        self.assertEqual([r.heading for r in gl], ["Destacado primero", "Guía galega"])
        self.assertEqual(gl[1].comment, "Comentario")
        self.assertEqual(len(gl[1].tags), 2)
        self.client.force_login(get_user_model().objects.create_superuser("admin", password="test"))
        self.assertContains(self.client.get(reverse("wagtailsnippets_club_resource:add")), "Autor o fuente")
