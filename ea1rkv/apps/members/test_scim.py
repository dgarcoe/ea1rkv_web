import json

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from .models import MemberIdentity

ROOT = "/integraciones/scim/v2/"
TOKEN = "a" * 48


@override_settings(MEMBER_SCIM_ENABLED=True, MEMBER_SCIM_TOKEN=TOKEN,
                   MEMBER_SCIM_ISSUER="https://directory.example.org/")
class DirectoryTests(TestCase):
    def setUp(self):
        self.client.defaults["HTTP_AUTHORIZATION"] = "Bearer " + TOKEN
        self.data = {"userName": "pilot", "externalId": "b" * 64, "active": True,
                     "emails": [{"value": "pilot@example.org"}]}

    def send(self, method="POST", data=None, path="Users"):
        return self.client.generic(method, ROOT + path,
                                   json.dumps(self.data if data is None else data),
                                   content_type="application/scim+json")

    def test_gate(self):
        with self.settings(MEMBER_SCIM_ENABLED=False):
            self.assertEqual(self.send().status_code, 404)
        with self.settings(MEMBER_SCIM_TOKEN=""):
            self.assertEqual(self.send().status_code, 404)
        self.client.defaults.clear()
        self.assertEqual(self.send().status_code, 401)
        self.assertFalse(MemberIdentity.objects.exists())

    def test_lifecycle(self):
        admin = get_user_model().objects.create_superuser("pilot", "pilot@example.org", "test")
        self.data["is_superuser"] = True
        first = self.send()
        self.assertEqual(first.status_code, 201)
        path = "Users/" + first.json()["id"]
        self.assertEqual(self.send().json(), first.json())
        self.data["userName"] = "renamed"
        self.assertEqual(self.send("PUT", self.data, path).json()["userName"], "renamed")
        patch = {"Operations": [{"op": "Replace", "path": "active", "value": False}]}
        self.assertFalse(self.send("PATCH", patch, path).json()["active"])
        self.assertEqual(self.send("DELETE", {}, path).status_code, 204)
        self.assertEqual(MemberIdentity.objects.get().access_version, 2)
        self.assertEqual(self.send().status_code, 409)
        self.assertTrue(self.send("PUT", self.data, path).json()["active"])
        self.assertEqual(MemberIdentity.objects.get().access_version, 3)
        self.assertEqual(get_user_model().objects.get().username, admin.username)
        admin.refresh_from_db()
        self.assertTrue(admin.is_superuser and admin.is_active)

    def test_conflicts_and_filters(self):
        path = "Users/" + self.send().json()["id"]
        self.data.update(externalId="c" * 64, userName="PILOT")
        self.assertEqual(self.send().status_code, 409)
        self.assertEqual(self.send("PUT", self.data, path).status_code, 409)
        self.data["userName"] = "second"
        self.assertEqual(self.send().status_code, 201)
        response = self.client.get(ROOT + "Users/", {"filter": 'userName eq "pilot"'})
        self.assertEqual(response.json()["totalResults"], 1)
        self.assertEqual(self.client.get(ROOT + "Users?count=0").json()["Resources"], [])
        self.assertEqual(self.client.get(ROOT + "Users?filter=bad").status_code, 400)
        with self.settings(MEMBER_SCIM_ISSUER="https://other.example.org/"):
            self.assertEqual(self.client.get(ROOT + path).status_code, 404)
            self.assertEqual(self.client.get(ROOT + "Users").json()["totalResults"], 0)

    def test_invalid_input(self):
        for attrs in ({"externalId": "unknown"}, {"active": "false"}, {"emails": [None]}):
            self.assertEqual(self.send(data={**self.data, **attrs}).status_code, 400)
        self.assertFalse(MemberIdentity.objects.exists())
        for kind in ("Schemas", "ResourceTypes", "ServiceProviderConfig"):
            self.assertEqual(self.client.get(ROOT + kind).status_code, 200)
