from datetime import date
from io import StringIO
from unittest.mock import patch
from urllib.parse import urlsplit
import time

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.utils import translation
from wagtail.models import Site

from .applications import MembershipApplication, MembershipSettings, IMAGE_CONSENT
from .application_forms import MembershipApplicationForm


class MembershipTests(TestCase):
    def setUp(self):
        translation.activate("es")
        self.addCleanup(translation.deactivate)
        cache.clear()
        call_command("setup_radioclub", stdout=StringIO())
        config = MembershipSettings.for_site(Site.objects.get(is_default_site=True))
        config.require_confirmation = True
        config.save()
        self.url = reverse("membership_apply")
        self.data = dict(full_name="Persona de prueba", callsign="", email="test@example.com",
                         address="Rúa de proba 1, Vigo", phone="600000000", identity_number="12345678Z",
                         message="Me gustaría conocer las cuotas", privacy_accepted="on")

    def test_page_and_submit_optional_consents(self):
        self.assertContains(self.client.get(self.url), "Hazte socio")
        self.assertEqual(self.client.post(self.url, self.data).status_code, 302)
        row = MembershipApplication.objects.get()
        self.assertEqual(row.status, "pending")
        self.assertEqual(row.email_verification, "pending")
        self.assertFalse(row.image_consent)
        self.assertFalse(row.directory_consent)
        self.assertTrue(row.privacy_snapshot)
        self.assertEqual(row.notification_status, "not_configured")
        self.assertContains(self.client.get(reverse("membership_thanks")), "Solicitud recibida")
        self.assertEqual(self.client.get(reverse("membership_thanks")).status_code, 302)

    def test_required_consent_and_csrf(self):
        self.assertEqual(self.client.post(self.url, {**self.data, "privacy_accepted": ""}).status_code, 400)
        self.assertFalse(MembershipApplication.objects.exists())
        self.assertEqual(Client(enforce_csrf_checks=True).post(self.url, self.data).status_code, 403)

    def test_languages_and_navigation(self):
        self.assertContains(self.client.get("/"), "Asóciate", count=3)
        MembershipSettings.objects.update(join_label_es="Únete al club")
        self.assertContains(self.client.get("/"), "Únete al club", count=3)
        self.assertContains(self.client.get("/gl/hazte-socio/"), "Faite socio")
        self.assertContains(self.client.get("/en/hazte-socio/"), "Join the club")
        self.assertContains(self.client.get(self.url), '/gl/hazte-socio/')

    def test_editable_copy_and_localized_privacy_snapshot(self):
        config = MembershipSettings.for_site(Site.objects.get(is_default_site=True))
        for language in ("es", "gl", "en"):
            setattr(config, "title_" + language, "Custom title " + language)
            setattr(config, "image_label_" + language, "Custom consent " + language)
            setattr(config, "privacy_notice" if language == "gl" else "privacy_notice_" + language,
                    "Private notice " + language)
        config.save()
        for language in ("es", "gl", "en"):
            cache.clear()
            path = self.url if language == "es" else "/" + language + self.url
            response = self.client.get(path)
            self.assertContains(response, "Custom title " + language)
            self.assertContains(response, "Private notice " + language)
            self.assertContains(response, "Custom consent " + language)
            for other in {"es", "gl", "en"} - {language}:
                self.assertNotContains(response, "Private notice " + other)
            self.client.post(path, {**self.data, "email": language + "@example.com"})
            row = MembershipApplication.objects.get(email=language + "@example.com")
            self.assertEqual(row.privacy_snapshot, "Private notice " + language)
            self.assertIn("Custom consent " + language, row.authorizations_snapshot)
        config.privacy_notice_es = "Edited later"
        config.save()
        self.assertEqual(MembershipApplication.objects.get(email="es@example.com").privacy_snapshot, "Private notice es")

    def test_form_fields_and_required_details(self):
        form = MembershipApplicationForm()
        self.assertEqual(set(form.fields), {"full_name", "email", "callsign", "message", "privacy_accepted", "website", "address", "phone", "identity_number", "image_consent", "directory_consent"})
        self.assertTrue(MembershipApplicationForm({**self.data, "message": "", "callsign": ""}).is_valid())
        for field in ("address", "phone", "identity_number"):
            self.assertFalse(MembershipApplicationForm({**self.data, field: ""}).is_valid())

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
            self.assertEqual(self.client.post(self.url, self.data).status_code, 503)
        self.assertEqual(MembershipApplication.objects.get().confirmation_status, "failed")
        self.assertEqual(MembershipApplication.objects.get().email_verification, "pending")
        cache.clear()
        self.assertEqual(self.client.post(self.url, self.data).status_code, 302)
        self.assertEqual(MembershipApplication.objects.count(), 1)

    def test_email_has_link_but_no_personal_details(self):
        from django.core import mail
        self.configure_email()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.url, self.data)
        self.assertEqual(len(mail.outbox), 2)
        self.assertNotIn(self.data["full_name"], mail.outbox[0].body)
        self.assertNotIn(self.data["identity_number"], mail.outbox[0].body)
        self.assertEqual(mail.outbox[0].to, [self.data["email"]])
        url = urlsplit(mail.outbox[0].body.splitlines()[-1]).path
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(MembershipApplication.objects.get().email_verification, "pending")
        self.assertEqual(Client(enforce_csrf_checks=True).post(url).status_code, 403)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.post(url).status_code, 200)
        row = MembershipApplication.objects.get()
        self.assertEqual(row.email_verification, "confirmed")
        self.assertIsNotNone(row.email_confirmed_at)
        self.assertEqual(mail.outbox[1].bcc, ["club@example.com"])
        self.assertIn("/admin/", mail.outbox[1].body)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(url)
        self.assertEqual(len(mail.outbox), 2)

    def confirmation_url(self):
        from django.core import mail
        return urlsplit(mail.outbox[-1].body.splitlines()[-1]).path

    def test_expired_tampered_and_replaced_tokens(self):
        self.client.post(self.url, self.data)
        url = self.confirmation_url()
        self.assertEqual(self.client.post(url.rstrip("/")+"x/").status_code, 400)
        with patch("django.core.signing.time.time", return_value=time.time()+49*3600):
            self.assertEqual(self.client.post(url).status_code, 400)
        cache.clear()
        self.client.post(self.url, self.data)
        new_url = self.confirmation_url()
        self.assertNotEqual(url, new_url)
        self.assertEqual(self.client.post(url).status_code, 400)
        self.assertEqual(self.client.post(new_url).status_code, 200)

    def test_email_throttle_across_ips_and_consent_snapshot(self):
        self.client.post(self.url, {**self.data, "image_consent": "on"})
        row = MembershipApplication.objects.get()
        self.assertTrue(row.image_consent)
        self.assertFalse(row.directory_consent)
        self.assertIn(str(IMAGE_CONSENT), row.authorizations_snapshot)
        self.assertEqual(self.client.post(self.url, self.data, REMOTE_ADDR="192.0.2.2").status_code, 429)

    def test_club_email_failure_does_not_undo_confirmation(self):
        self.configure_email()
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            self.client.post(self.url, self.data)
        with patch("ea1rkv.apps.members.application_views.EmailMessage.send", side_effect=OSError()):
            for callback in callbacks:
                callback()
        self.client.post(self.confirmation_url())
        row = MembershipApplication.objects.get()
        self.assertEqual(row.email_verification, "confirmed")
        self.assertEqual(row.notification_status, "failed")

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

    def test_submit_without_smtp_in_all_languages(self):
        MembershipSettings.objects.update(require_confirmation=False)
        for language, text in (("es", "No necesitas confirmar"), ("gl", "Non precisas confirmar"), ("en", "No email confirmation")):
            cache.clear()
            path = self.url if language == "es" else "/" + language + self.url
            with patch("ea1rkv.apps.members.application_views.EmailMessage.send", side_effect=OSError()) as send:
                response = self.client.post(path, {**self.data, "email": language + "@example.com"})
                self.assertEqual(response.status_code, 302)
                self.assertContains(self.client.get(response.url), text)
                send.assert_called_once()
            row = MembershipApplication.objects.get(email=language + "@example.com")
            self.assertEqual(row.email_verification, "not_required")
            self.assertIsNone(row.email_confirmed_at)
            self.assertEqual(row.confirmation_status, "failed")
        cache.clear()
        self.client.post(path, {**self.data, "email": "en@example.com"})
        self.assertEqual(MembershipApplication.objects.count(), 3)

    def test_multiple_recipients_validation_and_preservation(self):
        from django.core.exceptions import ValidationError
        config = MembershipSettings.for_site(Site.objects.get(is_default_site=True))
        config.notification_email = "club@example.com\nboard@example.com; CLUB@example.com, secretary@example.com"
        config.full_clean()
        self.assertEqual(config.notification_recipients(), ["club@example.com", "board@example.com", "secretary@example.com"])
        config.notification_email = "club@example.com\ninvalid-address"
        with self.assertRaises(ValidationError):
            config.full_clean()

    def test_localized_editable_email_and_multiple_club_recipients(self):
        from django.core import mail
        config = MembershipSettings.for_site(Site.objects.get(is_default_site=True))
        config.notification_email = "club@example.com\nboard@example.com"
        for lang in ("es", "gl", "en"):
            setattr(config, "confirmation_subject_" + lang, "Subject " + lang)
            setattr(config, "confirmation_body_" + lang, "Services " + lang + " https://ea1rkv.com/servicios/")
        config.save()
        for lang in ("es", "gl", "en"):
            cache.clear()
            path = self.url if lang == "es" else "/" + lang + self.url
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post(path, {**self.data, "email": lang + "@example.com"})
            email = mail.outbox[-2]
            self.assertEqual(email.subject, "Subject " + lang)
            self.assertIn("Services " + lang, email.body)
            self.assertIn("48", email.body)
            self.assertNotIn(self.data["identity_number"], email.body)
            url = urlsplit(email.body.splitlines()[-1]).path
            before = len(mail.outbox)
            self.client.get(url)
            self.assertEqual(len(mail.outbox), before)
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post(url)
            self.assertEqual(len(mail.outbox), before)
            self.assertEqual(mail.outbox[-1].bcc, ["club@example.com", "board@example.com"])
            self.assertEqual(mail.outbox[-1].to, [])

    def test_optional_confirmation_still_notifies_club_and_no_duplicate(self):
        MembershipSettings.objects.update(require_confirmation=False)
        from django.core import mail
        self.configure_email()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.url, self.data)
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[1].bcc, ["club@example.com"])
        self.assertEqual(MembershipApplication.objects.get().email_verification, "not_required")
        cache.clear()
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.url, self.data)
        self.assertEqual(len(mail.outbox), 2)

    def test_club_failure_without_confirmation_keeps_application(self):
        MembershipSettings.objects.update(require_confirmation=False)
        self.configure_email()
        with patch("ea1rkv.apps.members.application_views.EmailMessage.send", side_effect=OSError()):
            with self.captureOnCommitCallbacks(execute=True):
                response = self.client.post(self.url, self.data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(MembershipApplication.objects.get().notification_status, "failed")

    def test_optional_retry(self):
        MembershipSettings.objects.update(require_confirmation=False)
        from django.core import mail
        self.configure_email()
        with patch("ea1rkv.apps.members.application_views.EmailMessage.send", side_effect=OSError()):
            with self.captureOnCommitCallbacks(execute=True):
                self.client.post(self.url, self.data)
        row = MembershipApplication.objects.get()
        self.client.force_login(get_user_model().objects.create_superuser("retry", password="test"))
        url = reverse("wagtailsnippets_members_membershipapplication:edit", args=[row.pk])
        self.assertContains(self.client.get(url), "retry_mail")
        for _ in range(2):
            self.assertEqual(self.client.post(url, {"status": "pending", "notes": "", "retry_mail": "on"}).status_code, 302)
        self.assertEqual(len(mail.outbox), 2)
        self.assertNotIn("48", mail.outbox[-1].body)
        self.assertEqual(mail.outbox[-1].to, [row.email])
