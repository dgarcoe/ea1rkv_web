from unittest.mock import patch
from uuid import UUID

from django.test import TestCase, override_settings
from django.core import mail

from .models import MemberIdentity, DirectoryEvent
from .directory import Problem

GROUPS = {k: str(UUID(int=n)) for n, k in enumerate(("member","writer","editor","operator"), 1)}


@override_settings(CLUB_PORTAL=True, CLUB_DIRECTORY_ENABLED=True,
                   MEMBER_SCIM_ISSUER="https://example.test/",
                   CLUB_BOARD_UIDS={"b"*64}, CLUB_DIRECTORY_GROUPS=GROUPS,
                   CLUB_DIRECTORY_URL="https://example.test", CLUB_DIRECTORY_TOKEN="test-only",
                   CLUB_ACTIVATION_URL="https://example.test/recover/")
class DirectoryTests(TestCase):
    path = "/socios/directory/"

    def setUp(self):
        self.actor = MemberIdentity.objects.create(issuer="https://example.test/", uid="b"*64,
                                                   username="board", active=True)
        session = self.client.session
        session["portal_id"] = str(self.actor.pk)
        session["portal_version"] = 1
        session["portal_until"] = 4000000000
        session.save()
        self.user = dict(pk=42, uid="a"*64, username="pilot", name="Pilot",
                         email="pilot@example.org", type="internal", is_active=True,
                         is_superuser=False, groups=[GROUPS["member"]])
        self.fields = dict(operation="create", username="pilot", name="Pilot", email="pilot@example.org")
        self.empty = {"pagination":{"count":0}, "results":[]}

    @patch("ea1rkv.apps.members.directory.api")
    def test_create_permissions_and_invite(self, api):
        api.side_effect = [self.empty, self.empty, {"is_superuser":False}, self.user, self.user]
        result = self.client.post(self.path, self.fields, follow=True)
        self.assertContains(result, "Pendiente de sincronización")
        self.assertEqual(MemberIdentity.objects.count(), 1)
        self.assertEqual(api.call_args_list[3].args[1]["groups"], [GROUPS["member"]])
        target = result.context["target"]
        updated = dict(self.user, groups=self.user["groups"]+[GROUPS["operator"]])
        api.side_effect = [self.user, {"is_superuser":False}, {}, updated, updated]
        result = self.client.post(self.path, dict(operation="add", role="operator", target=target), follow=True)
        self.assertContains(result, "Operación realizada")
        self.assertEqual(api.call_args_list[-3].args, (f"groups/{GROUPS['operator']}/add_user/", {"pk":42}))
        api.side_effect = [updated, {"is_superuser":False}, {}, self.user]
        self.client.post(self.path, dict(operation="remove", role="operator", target=target))
        self.assertIn("remove_user", api.call_args_list[-2].args[0])
        api.side_effect = [self.user]
        self.client.post(self.path, dict(operation="invite", target=target))
        self.assertEqual(mail.outbox[0].to, ["pilot@example.org"])
        self.assertEqual(DirectoryEvent.objects.filter(result="ok").count(), 4)

    @patch("ea1rkv.apps.members.directory.api")
    def test_denials(self, api):
        self.client.post(self.path, dict(operation="add", target="fake", role="operator"))
        api.assert_not_called()
        api.return_value = {"pagination":{"count":1},"results":[self.user]}
        self.assertContains(self.client.post(self.path, self.fields), "Ya existe")
        api.return_value["results"][0]["is_superuser"] = True
        self.assertContains(self.client.post(self.path, dict(operation="find", username="pilot")), "protegido")
        api.side_effect = Problem("unavailable")
        self.assertContains(self.client.post(self.path, self.fields), "No se pudo verificar")
        with self.settings(CLUB_BOARD_UIDS=set()):
            from .models import ClubProfile
            ClubProfile.objects.create(identity=self.actor, name="Test", number=3)
            self.assertEqual(self.client.post(self.path, self.fields).status_code, 403)
        self.assertFalse(DirectoryEvent.objects.exists())
