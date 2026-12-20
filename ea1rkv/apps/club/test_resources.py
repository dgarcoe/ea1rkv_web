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
