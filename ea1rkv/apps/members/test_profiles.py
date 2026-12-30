from django.test import TestCase, Client, override_settings
from django.core.management import call_command
from io import StringIO

from .models import MemberIdentity, ClubProfile, ProfileChange


@override_settings(CLUB_PORTAL=True, MEMBER_SCIM_ISSUER="https://test.example/",
                   CLUB_BOARD_UIDS={"b"*64})
class ProfileTests(TestCase):
    path = "/socios/profile/"

    def setUp(self):
        call_command("setup_radioclub", stdout=StringIO())
        self.board = Client()
        for letter, client in [("b", self.board), ("a", self.client)]:
            actor = MemberIdentity.objects.create(issuer="https://test.example/", uid=letter*64,
                active=True, username=letter, email="pilot@example.org")
            session = client.session
            session.update(dict(portal_id=str(actor.pk), portal_until=4102444800, portal_version=1))
            session.save()
        self.profile = ClubProfile.objects.create(identity=actor, name="Persona", number=31)
        self.record = f"/socios/record/?id={self.profile.pk}"

    def test_change(self):
        self.assertEqual(self.client.get(self.record).status_code,403)
        self.assertEqual(self.client.post(self.path, {"operation":"personal","name":"Cambio",
            "birth_date":"1980-10-12","callsign":"TEST"}).status_code,302)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.name,"Persona")
        self.assertContains(self.board.get("/socios/board/?filter=requested"),"Persona")
        response = self.board.get(self.record)
        self.assertContains(response,"Cambio")
        revision = ProfileChange.objects.get().requested.isoformat()
        self.assertContains(response, revision)
        data = {"operation":"approve","revision":revision}
        self.assertEqual(self.client.post(self.path,data).status_code,403)
        self.assertEqual(self.board.post(self.record,data).status_code,302)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.name,"Cambio")
        self.assertFalse(ProfileChange.objects.exists())

    def test_departure(self):
        self.client.post(self.path, {"operation":"permissions","image_consent":"on"})
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.image_consent)
        self.assertEqual(self.board.post(self.record,{"operation":"permissions"}).status_code,403)
        self.assertEqual(self.board.post(self.record,{"operation":"leave"}).status_code,403)
        self.board.post(self.record,{"operation":"leave","confirm":"31"})
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.enabled or self.profile.image_consent)
        self.assertTrue(self.profile.departed)
        self.assertEqual(self.board.post("/socios/board/",{"toggle":self.profile.pk}).status_code,403)
        self.board.post(self.record,{"operation":"return","confirm":"31"})
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.enabled)
        self.assertFalse(self.profile.image_consent)
        self.assertNotContains(self.client.get(self.path),"Persona")
