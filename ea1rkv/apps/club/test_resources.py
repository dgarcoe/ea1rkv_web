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
        Resource.objects.create(title="Oculto", kind="web", url=item.url, visible=False)
        Resource.objects.create(title="Destacado primero", kind="tool", url=item.url,
                                featured=True, visible=True, position=500)
        response = self.client.get(page.url)
        self.assertNotContains(response, "Oculto")
        self.assertContains(response, "Autor")
        self.assertContains(response, "Antenas")
        self.assertContains(response, "resources.js")
        self.assertContains(response, 'data-section="web"', count=1)
        self.assertNotContains(response, 'data-section="document"')
        self.assertContains(response, "Páginas web de interés")
        self.assertLess(response.content.index(b'data-section="web"'),
                        response.content.index(b'data-section="tool"'))
        gl = library_context("gl")["resources"]
        self.assertEqual([r.heading for r in gl], ["Destacado primero", "Guía galega"])
        self.assertEqual(gl[1].comment, "Comentario")
        self.assertEqual(len(gl[1].tags), 2)
        self.client.force_login(get_user_model().objects.create_superuser("admin", password="test"))
        self.assertContains(self.client.get(reverse("wagtailsnippets_club_resource:add")), "Autor o fuente")

    def test_document_languages(self):
        from tempfile import TemporaryDirectory
        from django.test import override_settings
        from django.contrib.auth import get_user_model
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.urls import reverse
        from wagtail.documents import get_document_model
        from .resource_library import Resource, library_context
        call_command("setup_radioclub", stdout=StringIO())
        self.client.force_login(get_user_model().objects.create_superuser("docadmin", password="test"))
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            docs = [get_document_model().objects.create(title=code, file=SimpleUploadedFile(code+".pdf", b"%PDF-1.4")) for code in ("es","gl","pt")]
            url = reverse("wagtailsnippets_club_resource:add")
            data = {"title":"Manual", "kind":"document", "document":docs[0].pk, "document_language":"es",
                    "visible":"True", "position":10, "versions-TOTAL_FORMS":2, "versions-INITIAL_FORMS":0,
                    "versions-0-language":"gl", "versions-0-document":docs[1].pk, "versions-0-ORDER":1,
                    "versions-1-language":"pt", "versions-1-document":docs[2].pk, "versions-1-ORDER":2}
            self.assertContains(self.client.post(url, {**data, "versions-0-language":"es"}), "Ya hay un archivo")
            self.assertEqual(self.client.post(url, data).status_code, 302)
            self.assertEqual(Resource.objects.count(), 1)
            self.assertEqual([x[0] for x in library_context("gl")["resources"][0].files], ["gl"])
            response = self.client.get(ResourcesPage.objects.get(locale__language_code="es").url)
            self.assertContains(response, docs[0].url)
            for doc in docs[1:]:
                self.assertNotContains(response, doc.url)
            self.assertEqual(library_context("en")["resources"], [])
            Resource.objects.update(url="https://example.org/manual")
            self.assertFalse(library_context("en")["resources"])
            self.assertTrue(Resource().visible)
            Resource.objects.update(visible=False)
            self.assertFalse(library_context("gl")["resources"])
            Resource.objects.update(visible=True, document_language="")
            self.assertEqual(library_context("en")["resources"][0].files[0][2], docs[0])
