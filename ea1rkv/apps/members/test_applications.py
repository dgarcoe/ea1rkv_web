from datetime import date
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, Client
from django.urls import reverse
from wagtail.models import Site

from .applications import MembershipApplication, MembershipSettings
from .application_forms import MembershipApplicationForm


class MembershipTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command("setup_radioclub", stdout=StringIO())
        self.url = reverse("membership_apply")
        self.data = dict(full_name="Persona de prueba", callsign="", email="test@example.com",
                         message="Me gustaría conocer las cuotas", privacy_accepted="on")

    def test_page_and_submit_optional_consents(self):
        self.assertContains(self.client.get(self.url), "Hazte socio")
        self.assertEqual(self.client.post(self.url, self.data).status_code, 302)
        row = MembershipApplication.objects.get()
        self.assertEqual(row.status, "pending")
        self.assertTrue(row.privacy_snapshot)
        self.assertEqual(row.notification_status, "not_configured")
        self.assertContains(self.client.get(reverse("membership_thanks")), "Solicitud recibida")
        self.assertEqual(self.client.get(reverse("membership_thanks")).status_code, 302)

    def test_required_consent_and_csrf(self):
        self.assertEqual(self.client.post(self.url, {**self.data, "privacy_accepted": ""}).status_code, 400)
        self.assertFalse(MembershipApplication.objects.exists())
        self.assertEqual(Client(enforce_csrf_checks=True).post(self.url, self.data).status_code, 403)

    def test_languages_and_navigation(self):
        self.assertContains(self.client.get("/gl/hazte-socio/"), "Faite socio")
        self.assertContains(self.client.get("/en/hazte-socio/"), "Join the club")
        self.assertContains(self.client.get(self.url), '/gl/hazte-socio/')

    def test_form_has_only_contact_fields(self):
        form = MembershipApplicationForm()
        self.assertEqual(set(form.fields), {"full_name", "email", "callsign", "message", "privacy_accepted", "website"})
        self.assertTrue(MembershipApplicationForm({**self.data, "message": "", "callsign": ""}).is_valid())

    def test_honeypot_rate_limit_and_duplicates(self):
        self.client.post(self.url, {**self.data, "website": "bot"})
        self.assertFalse(MembershipApplication.objects.exists())
        self.client.post(self.url, self.data)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 429)
        cache.clear()
        self.client.post(self.url, self.data)
        self.assertEqual(MembershipApplication.objects.count(), 1)

    def configure_email(self):
        config = MembershipSettings.for_site(Site.objects.get(is_default_site=True))
        config.notification_email = "club@example.com"
        config.save()

    def test_failed_email_preserves_request(self):
        self.configure_email()
        with patch("ea1rkv.apps.members.application_views.EmailMessage.send", side_effect=OSError("smtp failure")):
            self.assertEqual(self.client.post(self.url, self.data).status_code, 302)
        self.assertEqual(MembershipApplication.objects.get().notification_status, "failed")

    def test_email_has_link_but_no_personal_details(self):
        from django.core import mail
        self.configure_email()
        self.client.post(self.url, self.data)
        self.assertEqual(len(mail.outbox), 1)
        self.assertNotIn(self.data["full_name"], mail.outbox[0].body)
        self.assertIn("/admin/", mail.outbox[0].body)

    def test_admin_permissions(self):
        self.client.post(self.url, self.data)
        url = reverse("wagtailsnippets_members_membershipapplication:list")
        self.assertEqual(self.client.get(url).status_code, 302)
        user = get_user_model().objects.create_user("editor", password="test", is_staff=True)
        self.client.force_login(user)
        self.assertIn(self.client.get(url).status_code, [302, 403])
        user.is_superuser = True
        user.save()
        self.assertContains(self.client.get(url), "Persona de prueba")
        edit_url = reverse("wagtailsnippets_members_membershipapplication:edit", args=[MembershipApplication.objects.get().pk])
        self.assertEqual(self.client.get(edit_url).status_code, 200)
