"""Private moderation notifications for newly submitted comments."""
import logging
import re

from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from django.core.validators import validate_email
from django.urls import reverse

logger = logging.getLogger(__name__)


def notification_recipients(value):
    addresses, seen = [], set()
    for address in re.split(r"[\n\r,;]+", value or ""):
        address = address.strip()
        if not address:
            continue
        validate_email(address)
        if address.casefold() not in seen:
            addresses.append(address)
            seen.add(address.casefold())
    return addresses


def validate_notification_emails(value):
    notification_recipients(value)


def notify_pending_comment(comment_id, recipients):
    from .models import BlogComment

    comment = BlogComment.objects.filter(pk=comment_id, status="pending").first()
    if not comment or not recipients:
        return
    try:
        url = settings.WAGTAILADMIN_BASE_URL.rstrip("/") + reverse(
            "wagtailsnippets_blog_blogcomment:edit", args=[comment.pk]
        )
        message = EmailMessage(
            subject="EA1RKV: nuevo comentario pendiente de revisión",
            body=f"Hay un nuevo comentario pendiente de revisión (referencia {comment.pk}).\n\n"
                 f"Revísalo en el administrador:\n{url}\n\n"
                 "Es necesario iniciar sesión con permisos de moderación.",
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[], bcc=recipients,
            connection=get_connection(timeout=10),
        )
        if message.send() != 1:
            raise RuntimeError("El servidor no aceptó el mensaje")
        logger.info("Aviso de comentario enviado id=%s", comment.pk)
    except Exception as exc:
        # Do not log addresses, credentials or user-submitted text.
        logger.error("Fallo de correo de comentario id=%s tipo=%s", comment.pk, type(exc).__name__)
