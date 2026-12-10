from unittest.mock import patch

from django.core import mail
from django.core.exceptions import ValidationError
from django.test import override_settings
from wagtail.models import Site

from .models import BlogComment, BlogCommentSettings
from .notifications import notification_recipients
from .test_comments import CommentTests


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                   WAGTAILADMIN_BASE_URL="https://ea1rkv.com")
class NotificationTests(CommentTests):
    def setUp(self):
        super().setUp()
        self.config = BlogCommentSettings.for_site(Site.objects.get(is_default_site=True))
        self.config.notification_emails = "one@example.org; two@example.org\nONE@example.org"
        self.config.save()
        mail.outbox = []

    def submit(self, data=None):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post(self.page.url, data or self.data)

    def test_delivery_and_no_resend_on_moderation(self):
        response = self.submit()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [])
        self.assertEqual(message.bcc, ["one@example.org", "two@example.org"])
        self.assertIn("https://ea1rkv.com/admin/", message.body)
        self.assertNotIn(self.data["text"], message.body)
        comment = BlogComment.objects.get()
        comment.status = "approved"
        comment.save()
        self.assertEqual(len(mail.outbox), 1)

    def test_failure_preserves_pending_comment(self):
        with patch("ea1rkv.apps.blog.notifications.EmailMessage.send", side_effect=OSError), self.assertLogs("ea1rkv.apps.blog.notifications", level="ERROR"):
            self.assertEqual(self.submit().status_code, 302)
        self.assertEqual(BlogComment.objects.get().status, "pending")

    def test_disabled(self):
        self.config.notification_emails = ""
        self.config.save()
        self.submit()
        self.assertEqual(mail.outbox, [])

    def test_spam_has_no_notice(self):
        with patch("ea1rkv.apps.blog.views.spam_reason", return_value="spam"):
            self.submit()
        self.assertEqual(BlogComment.objects.get().status, "spam")
        self.assertEqual(mail.outbox, [])

    def test_invalid_honeypot_and_rate_limited(self):
        self.submit({**self.data, "website": "bot"})
        self.submit({**self.data, "consent": ""})
        self.assertEqual(mail.outbox, [])
        self.submit()
        self.assertEqual(self.submit().status_code, 429)
        self.assertEqual(len(mail.outbox), 1)

    def test_validation(self):
        with self.assertRaises(ValidationError):
            notification_recipients("valid@example.org; invalid")
        self.config.notification_emails = "invalid"
        with self.assertRaises(ValidationError):
            self.config.full_clean()
