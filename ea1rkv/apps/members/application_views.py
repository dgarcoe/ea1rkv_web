import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.mail import EmailMessage
from django.core import signing
from django.db import transaction
from django.shortcuts import render, redirect
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.crypto import salted_hmac
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from django.views.decorators.debug import sensitive_post_parameters

from .application_forms import MembershipApplicationForm
from .applications import MembershipApplication, MembershipSettings, IMAGE_CONSENT, DIRECTORY_CONSENT

logger = logging.getLogger(__name__)


def notify_application(application, config):
    if not config.notification_email or application.notification_status == "sent":
        return
    # Notification contains no identity numbers, addresses or other form contents.
    url = settings.WAGTAILADMIN_BASE_URL.rstrip("/") + reverse(
        "wagtailsnippets_members_membershipapplication:edit", args=[application.pk])
    message = EmailMessage(
        "EA1RKV: nueva consulta para asociarse",
        f"Hay una nueva consulta pendiente de respuesta.\nReferencia: {application.reference}\n\nConsulta los datos en el administrador:\n{url}",
        settings.DEFAULT_FROM_EMAIL, to=[], bcc=config.notification_recipients(),
        connection=None,
    )
    try:
        from django.core.mail import get_connection
        message.connection = get_connection(timeout=10)
        delivered = message.send()
        application.notification_status = "sent" if delivered else "failed"
    except Exception:
        application.notification_status = "failed"
        logger.warning("Fallo de aviso de solicitud de socio id=%s", application.pk)
    application.save(update_fields=["notification_status"])


def send_confirmation(application, config):
    """Rotate the signed link on resend. Do not include form data in the email."""
    application.confirmation_nonce = uuid.uuid4()
    application.save(update_fields=["confirmation_nonce"])
    token = signing.dumps({"reference": str(application.reference), "nonce": str(application.confirmation_nonce)}, salt="membership-confirmation")
    with translation.override(application.language):
        url = settings.WAGTAILADMIN_BASE_URL.rstrip("/") + reverse("membership_confirm", args=[token])
        subject, introduction = config.confirmation_copy(application.language)
        body = introduction.strip() + "\n\n" + _("Has enviado una solicitud al radioclub. Abre este enlace y pulsa Confirmar correo. Caduca en 48 horas. Si no has enviado la solicitud, ignora este mensaje.") + "\n\n" + url
    return deliver_applicant(application, subject, body)


def send_welcome(application, config):
    code = application.language.split("-")[0]
    if code not in ("es", "gl", "en"):
        code = "es"
    return deliver_applicant(application, getattr(config, "welcome_subject_" + code),
                             getattr(config, "welcome_body_" + code))


def deliver_applicant(application, subject, body):
    try:
        from django.core.mail import get_connection
        sent = EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, [application.email],
                            connection=get_connection(timeout=10)).send()
        application.confirmation_status = "sent" if sent else "failed"
    except Exception:
        application.confirmation_status = "failed"
        logger.warning("Fallo de correo al solicitante id=%s", application.pk)
    application.save(update_fields=["confirmation_status"])
    return application.confirmation_status == "sent"


@never_cache
@sensitive_post_parameters()
@csrf_protect
@require_http_methods(["GET", "POST"])
def membership_apply(request):
    config = MembershipSettings.for_request(request)
    copy = config.public_copy(translation.get_language())
    form = MembershipApplicationForm(request.POST if request.method == "POST" else None, public_copy=copy)
    status = 200
    if request.method == "POST":
        if form.is_valid():
            if not form.cleaned_data["website"]:
                # Short-lived pseudonymous key; no IP stored in the application.
                key = "membership:" + salted_hmac("membership", request.META.get("REMOTE_ADDR", "")).hexdigest()
                if not cache.add(key, True, timeout=60):
                    form.add_error(None, _("Espera un minuto antes de enviar otra solicitud."))
                    status = 429
                else:
                    # Ignore repeat submissions without revealing existing applicants.
                    duplicate = MembershipApplication.objects.filter(
                        site=config.site, email__iexact=form.cleaned_data["email"],
                        message=form.cleaned_data["message"],
                        full_name=form.cleaned_data["full_name"],
                        address=form.cleaned_data["address"], phone=form.cleaned_data["phone"],
                        identity_number=form.cleaned_data["identity_number"],
                        callsign=form.cleaned_data["callsign"],
                        image_consent=form.cleaned_data["image_consent"],
                        directory_consent=form.cleaned_data["directory_consent"],
                        privacy_snapshot=copy["privacy_notice"],
                        authorizations_snapshot=copy["image_label"] + "\n" + copy["directory_label"],
                        created_at__gte=timezone.now()-timedelta(days=1),
                    ).first()
                    mail_key = "membership-email:" + salted_hmac("membership-email", form.cleaned_data["email"].lower()).hexdigest()
                    if not cache.add(mail_key, True, timeout=300):
                        form.add_error(None, _("Espera cinco minutos antes de volver a solicitar el correo de confirmación."))
                        return render_form(request, form, config, status=429)
                    if not duplicate:
                        application = form.save(commit=False)
                        application.privacy_snapshot = copy["privacy_notice"]
                        application.authorizations_snapshot = copy["image_label"] + "\n" + copy["directory_label"]
                        application.email_verification = "pending" if config.require_confirmation else "not_required"
                        application.site = config.site
                        application.language = translation.get_language() or "es"
                        application.save()
                    else:
                        application = duplicate
                    if not duplicate:
                        transaction.on_commit(lambda: notify_application(application, config), robust=True)
                        if application.email_verification == "not_required":
                            send_welcome(application, config)
                    if application.email_verification == "pending" and not send_confirmation(application, config):
                        form.add_error(None, _("Hemos guardado la solicitud, pero no se ha podido enviar la confirmación. Inténtalo de nuevo en cinco minutos o contacta con el club."))
                        return render_form(request, form, config, status=503)
                    request.session["membership_submitted"] = True
                    return redirect("membership_thanks")
            else:
                request.session["membership_submitted"] = True
                return redirect("membership_thanks")
        else:
            status = 400
    return render_form(request, form, config, status)


def render_form(request, form, config, status=200):
    fields = list(form.visible_fields())
    return render(request, "members/application.html", {
        "copy": config.public_copy(translation.get_language()),
        "form": form, "config": config, "personal_fields": fields[:7],
        "consent_fields": fields[7:],
    }, status=status)


@never_cache
def membership_thanks(request):
    if not request.session.pop("membership_submitted", False):
        return redirect("membership_apply")
    return render(request, "members/application_thanks.html", {
        "require_confirmation": MembershipSettings.for_request(request).require_confirmation,
    })


@never_cache
@csrf_protect
@require_http_methods(["GET", "POST"])
def membership_confirm(request, token):
    # GET only presents the confirmation button: mail scanners must not confirm it.
    try:
        data = signing.loads(token, salt="membership-confirmation", max_age=48*3600)
        with transaction.atomic():
            application = MembershipApplication.objects.select_for_update().get(
                reference=data["reference"], confirmation_nonce=data["nonce"])
            if application.email_verification not in ("confirmed", "pending"):
                raise signing.BadSignature()
            confirmed = application.email_verification == "confirmed"
            if request.method == "POST" and not confirmed:
                application.email_verification = "confirmed"
                application.email_confirmed_at = timezone.now()
                application.save(update_fields=["email_verification", "email_confirmed_at"])
                confirmed = True
        response = render(request, "members/application_confirm.html", {"confirmed": confirmed})
    except (signing.BadSignature, MembershipApplication.DoesNotExist, KeyError, ValueError):
        response = render(request, "members/application_confirm.html", {"invalid": True}, status=400)
    response["Referrer-Policy"] = "no-referrer"
    return response
