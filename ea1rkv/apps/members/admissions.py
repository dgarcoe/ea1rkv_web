from functools import partial

from django import forms
from django.conf import settings
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect
from wagtail.models import Site

from . import directory
from .models import AdmissionRequest, ClubProfile, MemberIdentity, MembershipApplication, PortalEvent


class Approval(forms.Form):
    number = forms.IntegerField(min_value=1, max_value=2147483647)
    username = directory.Account.base_fields["username"]
    reviewed = forms.BooleanField()


def welcome(pk):
    if not AdmissionRequest.objects.filter(pk=pk, state="ready").update(state="sending"):
        return
    row = AdmissionRequest.objects.select_related("application", "profile__identity").get(pk=pk)
    app = row.application
    lang = app.language.split("-")[0]
    intro, prompt = {
        "gl": ("A túa alta no radioclub está aprobada.", "Para establecer o teu contrasinal:"),
        "en": ("Your club membership has been approved.", "To set your password:"),
    }.get(lang, ("Tu alta en el radioclub está aprobada.", "Para establecer tu contraseña:"))
    prefix = {"en": "/en", "gl": "/gl"}.get(lang, "")
    body = f"{intro}\n\nEA1RKV · #{row.number} · {row.username}\n{settings.WAGTAILADMIN_BASE_URL.rstrip('/')}{prefix}/socios/"
    if settings.CLUB_ACTIVATION_URL.startswith("https://"):
        body += f"\n{prompt} {settings.CLUB_ACTIVATION_URL}"
    try:
        sent = send_mail("EA1RKV · " + intro, body, settings.DEFAULT_FROM_EMAIL, [app.email])
    except Exception:
        sent = False
    AdmissionRequest.objects.filter(pk=pk).update(state="sent" if sent else "failed")


@transaction.atomic
def complete(pk):
    row = AdmissionRequest.objects.select_for_update().get(pk=pk)
    if row.state != "waiting":
        return
    app = MembershipApplication.objects.select_for_update().get(pk=row.application_id)
    identity = MemberIdentity.objects.select_for_update().filter(
        issuer=settings.MEMBER_SCIM_ISSUER, uid=row.uid, active=True).first()
    if not identity:
        return
    if (identity.email.casefold() != app.email.casefold() or identity.username != row.username
            or app.status == "closed" or not app.privacy_accepted
            or app.email_verification not in ("confirmed", "not_required")):
        raise directory.Problem("conflict")
    row.profile = ClubProfile.objects.create(identity=identity, name=app.full_name,
        number=row.number, callsign=app.callsign, phone=app.phone, address=app.address,
        identity_number=app.identity_number, image_consent=app.image_consent,
        directory_consent=app.directory_consent)
    PortalEvent.objects.create(actor=row.actor, subject=row.profile, action="admit")
    app.status = "closed"
    app.save(update_fields=["status"])
    row.state = "ready"
    row.save(update_fields=["profile", "state"])
    transaction.on_commit(partial(welcome, pk))


def synced(uid):
    if not settings.CLUB_PORTAL or not settings.CLUB_DIRECTORY_ENABLED:
        return
    pk = AdmissionRequest.objects.filter(uid=uid, state="waiting").values_list("pk", flat=True).first()
    if pk:
        try:
            complete(pk)
        except (IntegrityError, directory.Problem):
            # Leave it in the board's queue for manual reconciliation.
            pass


def approve(app, actor, data):
    form = Approval(data)
    if (not form.is_valid() or not app.privacy_accepted or len(app.full_name) > 150
            or app.email_verification not in ("confirmed", "not_required") or app.status == "closed"):
        raise directory.Problem("conflict")
    number = form.cleaned_data["number"]
    username = form.cleaned_data["username"]
    existing = data["decision"] == "link"
    if existing:
        identity = MemberIdentity.objects.get(pk=data["selected"], active=True,
                                               issuer=settings.MEMBER_SCIM_ISSUER)
        if (identity.username != username or identity.email.casefold() != app.email.casefold()
                or hasattr(identity, "clubprofile") or identity.uid in settings.CLUB_BOARD_UIDS):
            raise directory.Problem("conflict")
    elif not directory.configured():
        raise directory.Problem("config")
    with transaction.atomic():
        app = MembershipApplication.objects.select_for_update().exclude(status="closed").get(pk=app.pk)
        if ClubProfile.objects.filter(number=number).exists():
            raise directory.Problem("conflict")
        previous = AdmissionRequest.objects.filter(application=app).first()
        if previous:
            if previous.state != "review" or not existing:
                raise directory.Problem("conflict")
            row = previous
            row.actor, row.number, row.username = actor, number, username
        else:
            row = AdmissionRequest(application=app, actor=actor, number=number, username=username)
        if existing:
            row.uid, row.state = identity.uid, "waiting"
        row.save()
    if not existing:
        try:
            user = directory.create(actor, {"username": username, "name": app.full_name, "email": app.email})
            row.uid = user["uid"]
            row.state = "waiting"
            row.save(update_fields=["uid", "state"])
        except (directory.Problem, KeyError, ValueError, TypeError, IntegrityError):
            AdmissionRequest.objects.filter(pk=row.pk).update(state="review")
            raise
    complete(row.pk)


def requests_view(request, actor, ctx):
    apps = MembershipApplication.objects.filter(site=Site.find_for_request(request))
    if request.method == "POST":
        app = get_object_or_404(apps, reference=request.POST.get("application"))
        try:
            decision = request.POST.get("decision")
            if decision in ("create", "link"):
                approve(app, actor, request.POST)
            elif decision == "retry":
                row = app.admissionrequest
                if row.state == "failed" and row.profile.enabled and row.profile.identity.active:
                    AdmissionRequest.objects.filter(pk=row.pk, state="failed").update(state="ready")
                    welcome(row.pk)
                else:
                    complete(row.pk)
            else:
                raise directory.Problem("conflict")
            return redirect("portal_section", section="applications")
        except directory.Problem as exc:
            ctx["issue"] = str(exc)
        except (IntegrityError, KeyError, ValueError, TypeError, MemberIdentity.DoesNotExist,
                MembershipApplication.DoesNotExist, AdmissionRequest.DoesNotExist):
            ctx["issue"] = "conflict"
    pending = apps.exclude(status="closed") | apps.filter(admissionrequest__state__in=["failed","sending","ready"])
    rows = Paginator(pending.select_related("admissionrequest").order_by("-created_at"), 12).get_page(request.GET.get("p"))
    for app in rows:
        app.matches = MemberIdentity.objects.filter(issuer=settings.MEMBER_SCIM_ISSUER,
            email__iexact=app.email, active=True, clubprofile=None).exclude(uid__in=settings.CLUB_BOARD_UIDS)
    ctx.update(apps=rows, recent=apps.filter(admissionrequest__state="sent").select_related(
        "admissionrequest").order_by("-admissionrequest__created")[:5])
