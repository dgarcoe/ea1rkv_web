import logging
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.mail import EmailMessage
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
from .applications import MembershipApplication, MembershipSettings

logger = logging.getLogger(__name__)


def notify_application(application, config):
    if not config.notification_email:
        return
    # Notification contains no identity numbers, addresses or other form contents.
    url = settings.WAGTAILADMIN_BASE_URL.rstrip("/") + reverse(
        "wagtailsnippets_members_membershipapplication:edit", args=[application.pk])
    message = EmailMessage(
        "EA1RKV: nueva consulta para asociarse",
        f"Hay una nueva consulta pendiente de respuesta.\nReferencia: {application.reference}\n\nConsulta los datos en el administrador:\n{url}",
        settings.DEFAULT_FROM_EMAIL, [config.notification_email],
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


@never_cache
@sensitive_post_parameters()
@csrf_protect
@require_http_methods(["GET", "POST"])
def membership_apply(request):
    config = MembershipSettings.for_request(request)
    form = MembershipApplicationForm(request.POST if request.method == "POST" else None)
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
                        email__iexact=form.cleaned_data["email"],
                        message=form.cleaned_data["message"],
                        created_at__gte=timezone.now()-timedelta(days=1),
                    ).exists()
                    if not duplicate:
                        application = form.save(commit=False)
                        application.privacy_snapshot = config.privacy_notice
                        application.language = translation.get_language() or "es"
                        application.save()
                        notify_application(application, config)
                    request.session["membership_submitted"] = True
                    return redirect("membership_thanks")
            else:
                request.session["membership_submitted"] = True
                return redirect("membership_thanks")
        else:
            status = 400
    fields = list(form.visible_fields())
    return render(request, "members/application.html", {
        "form": form, "config": config, "personal_fields": fields[:4],
        "consent_fields": fields[4:],
    }, status=status)


@never_cache
def membership_thanks(request):
    if not request.session.pop("membership_submitted", False):
        return redirect("membership_apply")
    return render(request, "members/application_thanks.html")
