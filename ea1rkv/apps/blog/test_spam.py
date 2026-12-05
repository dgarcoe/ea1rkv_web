from datetime import timedelta
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import BlogIndexPage, BlogPage, BlogComment
from .spam import spam_reason, purge_spam


class SpamTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command("setup_radioclub", stdout=StringIO())
        self.page = BlogIndexPage.objects.first().add_child(instance=BlogPage(
            title="Spam test", slug="spam-test", intro="Intro", body=[], comments_enabled=True))
        self.page.save_revision().publish()

    def test_radio_links_remain_pending(self):
        for text in ["73 EA1RFI", "FT8 y CW: https://qrz.com https://arrl.org", "¿Cómo se combate el spam?"]:
            self.assertEqual(spam_reason(text), "")

    def test_submission_is_quarantined_and_never_public(self):
        text = "buy backlinks https://example.com"
        response = self.client.post(self.page.url, {"name": "Test", "text": text, "consent": "on"})
        self.assertEqual(response.status_code, 302)
        row = BlogComment.objects.get()
        self.assertEqual(row.status, "spam")
        self.assertIsNotNone(row.spam_since)
        self.assertNotContains(self.client.get(self.page.url), text)

    def test_repeated_known_spam_and_link_flood(self):
        text = "Una publicidad repetida suficientemente larga para comprobar el filtro"
        BlogComment.objects.create(page=self.page, name="Bot", text=text, status="spam")
        self.assertTrue(spam_reason(text.upper()))
        self.assertTrue(spam_reason(" ".join(f"https://example.com/{i}" for i in range(5))))
        self.assertEqual(spam_reason("Gracias por el artículo"), "")

    def test_retention_and_recovery(self):
        old = timezone.now() - timedelta(days=31)
        spam = BlogComment.objects.create(page=self.page, name="Bot", text="Spam", status="spam")
        recovered = BlogComment.objects.create(page=self.page, name="User", text="Real", status="spam")
        pending = BlogComment.objects.create(page=self.page, name="User", text="Review")
        fresh = BlogComment.objects.create(page=self.page, name="Bot", text="New", status="spam")
        BlogComment.objects.filter(pk__in=[spam.pk, recovered.pk]).update(spam_since=old)
        recovered.refresh_from_db()
        recovered.status = "approved"
        recovered.save(update_fields=["status"])
        self.assertIsNone(recovered.spam_since)
        self.assertEqual(purge_spam(), 1)
        self.assertEqual(set(BlogComment.objects.values_list("pk", flat=True)), {recovered.pk, pending.pk, fresh.pk})
        recovered.status = "spam"
        recovered.save()
        self.assertGreater(recovered.spam_since, old)

    def test_admin_hides_spam_but_filter_allows_recovery(self):
        user = get_user_model().objects.create_superuser("moderator", "admin@example.com", "test")
        self.client.force_login(user)
        BlogComment.objects.create(page=self.page, name="SpamMarker", text="Bad", status="spam")
        BlogComment.objects.create(page=self.page, name="PendingMarker", text="Good")
        url = reverse("wagtailsnippets_blog_blogcomment:list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "PendingMarker")
        self.assertNotContains(response, "SpamMarker")
        self.assertContains(self.client.get(url, {"status": "spam"}), "SpamMarker")
