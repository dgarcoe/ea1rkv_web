from unittest.mock import patch

from django.core import mail
from django.test import TestCase, override_settings
from wagtail.models import Site

from .models import AdmissionRequest, MemberIdentity, MembershipApplication, ClubProfile


@override_settings(CLUB_PORTAL=True, CLUB_DIRECTORY_ENABLED=True,
                   MEMBER_SCIM_ISSUER="https://example.test/", CLUB_BOARD_UIDS={"b"*64},
                   MEMBER_SCIM_TOKEN="z"*48, MEMBER_SCIM_ENABLED=True)
class AdmissionsTests(TestCase):
    path = "/socios/applications/"

    def setUp(self):
        actor = MemberIdentity.objects.create(issuer="https://example.test/", uid="b"*64,
                                               username="board", active=True)
        session = self.client.session
        session.update(dict(portal_id=str(actor.pk), portal_version=1, portal_until=4000000000))
        session.save()
        self.app = MembershipApplication.objects.create(site=Site.objects.get(is_default_site=True),
            full_name="Persona", email="pilot@example.org", callsign="TEST", language="gl",
            phone="123", address="Vigo", email_verification="confirmed", privacy_accepted=True)
        self.data = dict(application=str(self.app.reference), number=123, username="pilot",
                         reviewed="on", decision="create")

    @patch("ea1rkv.apps.members.directory.configured", return_value=True)
    @patch("ea1rkv.apps.members.directory.create", return_value={"uid":"a"*64})
    def test_scim(self, create, config):
        self.assertContains(self.client.get(self.path), "Persona")
        self.assertEqual(self.client.post(self.path,self.data).status_code,302)
        self.client.post(self.path,self.data)
        self.assertEqual(create.call_count,1)
        self.assertFalse(ClubProfile.objects.exists())
        for _ in range(2):
            with self.captureOnCommitCallbacks(execute=True):
                result = self.client.post("/integraciones/scim/v2/Users", {
                    "userName":"pilot","externalId":"a"*64,"active":True,
                    "emails":[{"value":self.app.email}]}, content_type="application/json",
                    HTTP_AUTHORIZATION="Bearer "+"z"*48)
                self.assertIn(result.status_code,(200,201))
        profile = ClubProfile.objects.get()
        self.assertEqual((profile.number, profile.phone, profile.address),(123,"123","Vigo"))
        self.assertEqual(len(mail.outbox),1)
        self.assertIn("A túa alta", mail.outbox[0].body)
        self.assertEqual(AdmissionRequest.objects.get().state,"sent")

    def test_link_and_mail_failure(self):
        identity = MemberIdentity.objects.create(issuer="https://example.test/", uid="a"*64,
            email=self.app.email, username="pilot",active=True)
        self.data.update(decision="link", selected=str(identity.pk))
        self.app.email_verification="pending"
        self.app.save()
        self.client.post(self.path,self.data)
        self.assertFalse(AdmissionRequest.objects.exists())
        self.app.email_verification="not_required"
        self.app.save()
        with patch("ea1rkv.apps.members.admissions.send_mail",return_value=0), self.captureOnCommitCallbacks(execute=True):
            self.client.post(self.path,self.data)
        self.assertEqual(AdmissionRequest.objects.get().state,"failed")
        for _ in range(2):
            self.client.post(self.path,dict(self.data, decision="retry"))
        self.assertEqual(len(mail.outbox),1)
        self.assertEqual(ClubProfile.objects.count(),1)
