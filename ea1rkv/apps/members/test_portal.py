from unittest.mock import patch
from django.test import Client, override_settings
from . import test_private
from .models import MemberIdentity, ClubProfile, PortalEvent


class PortalTests(test_private.PrivateDocumentsTests):
    @override_settings(CLUB_PORTAL=True, MEMBER_SCIM_ISSUER="https://id.example/",
                       CLUB_BOARD_UIDS={"b"*64})
    @patch("ea1rkv.apps.members.portal.verify", return_value=True)
    def test_portal(self, verify):
        self.assertContains(self.client.get("/"), "Área de socios")
        self.assertEqual(self.login().status_code, 302)
        self.assertEqual(self.client.get(self.url).status_code, 302)
        for name in ("board", "member"):
            identity = MemberIdentity.objects.create(issuer="https://id.example/", username=name,
                                                     active=True, uid=name[0]*64)
        board = Client()
        path = "/socios/board/"
        self.assertEqual(board.post("/socios/", {"username":"board","password":"x"}).status_code, 302)
        self.assertContains(board.get(path), "Dar de alta")
        self.assertEqual(board.post(path, {"identity":identity.pk,"number":5,"name":"Persona"}).status_code, 302)
        self.assertEqual(self.client.post("/socios/", {"username":"member","password":"x"}).status_code, 302)
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertContains(self.client.get("/gl/socios/profile/"), "Enderezo")
        self.client.post("/socios/profile/", {"phone":"123", "number":"7"})
        profile = ClubProfile.objects.get()
        self.assertEqual((profile.phone, profile.number), ("123", 5))
        self.assertContains(self.client.get("/socios/documents/"), "Acta secreta")
        self.assertEqual(b"".join(self.client.get(self.url).streaming_content), b"private-pdf-content")
        self.assertTrue(PortalEvent.objects.filter(action="download", actor=identity).exists())
        for _ in range(2):
            self.assertEqual(board.post(path, {"toggle":profile.pk}).status_code, 302)
            self.assertEqual(self.client.get(self.url).status_code, 302)
