from io import StringIO
from django.core.management import call_command
from django.test import TestCase, override_settings
from ea1rkv.apps.blog.models import BlogIndexPage
from .models import BlogIdentity, MemberIdentity
from .blog_roles import EDITOR, WRITER


@override_settings(BLOG_SCIM_ENABLED=True, BLOG_SCIM_TOKEN="z" * 48,
                   MEMBER_SCIM_TOKEN="a" * 48, MEMBER_SCIM_ISSUER="https://example.org/")
class BlogRolesTests(TestCase):
    def test_blog_access(self):
        call_command("setup_radioclub", stdout=StringIO())
        url = "/integraciones/blog/scim/v2/Users"
        data = dict(userName="test", externalId="c"*64, active=True, userType=WRITER)
        self.assertEqual(self.client.get(url, HTTP_AUTHORIZATION="Bearer "+"a"*48).status_code, 401)
        self.client.defaults["HTTP_AUTHORIZATION"] = "Bearer "+"z"*48
        result = self.client.post(url, data, content_type="application/json")
        self.assertEqual(result.status_code, 201)
        url += "/" + result.json()["id"]
        user = BlogIdentity.objects.get().user
        self.assertFalse(user.has_usable_password())
        self.assertTrue(user.has_perm("wagtailadmin.access_admin"))
        blog = BlogIndexPage.objects.first()
        self.assertTrue(blog.permissions_for_user(user).can_add_subpage())
        self.assertFalse(blog.permissions_for_user(user).can_publish())
        for role in (EDITOR, "urv-web-editores", WRITER):
            data["userType"] = role
            self.assertEqual(self.client.put(url, data, content_type="application/json").status_code, 200)
            user = BlogIdentity.objects.get().user
            self.assertEqual(user.is_active, role in (EDITOR, WRITER))
            self.assertEqual(blog.permissions_for_user(user).can_publish(), role == EDITOR)
            self.assertFalse(blog.get_parent().permissions_for_user(user).can_edit())
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertFalse(BlogIdentity.objects.get().user.is_active)
        self.assertFalse(MemberIdentity.objects.exists())
