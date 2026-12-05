"""Private membership requests, separate from the public member directory."""
import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _
from wagtail.admin.panels import FieldPanel
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting


PRIVACY_NOTICE = """Responsable: Unión de Radioafeccionados de Vigo-Val Miñor (G36783611), Rúa Camiño da Galindra 16, local 2, 36213 Vigo.
Usaremos tu nombre, correo, indicativo opcional y mensaje para responder a tu consulta sobre cómo asociarte. Esta petición no supone el alta como socio ni la suscripción a publicidad.
Conservaremos la consulta durante su atención y el seguimiento necesario. Puedes solicitar acceso, rectificación o supresión y contactar sobre tus datos en ea1rkv@ea1rkv.com."""


@register_setting
class MembershipSettings(BaseSiteSetting):
    notification_email = models.EmailField("Correo para avisos de solicitudes", blank=True,
        help_text="Por ejemplo ea1rkv@ea1rkv.com. Vacío: guardar solicitudes sin enviar email.")
    privacy_notice = models.TextField("Información de protección de datos", default=PRIVACY_NOTICE)
    panels = [FieldPanel("notification_email"), FieldPanel("privacy_notice")]

    class Meta:
        verbose_name = "Información para nuevos socios"


class MembershipApplication(models.Model):
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField("Fecha de solicitud", auto_now_add=True)
    full_name = models.CharField(_("Nombre y apellidos"), max_length=200)
    callsign = models.CharField(_("Indicativo (si lo tienes)"), max_length=30, blank=True)
    email = models.EmailField(_("Correo electrónico"))
    message = models.TextField(_("Mensaje (opcional)"), max_length=3000, blank=True)
    privacy_accepted = models.BooleanField(default=False)
    privacy_snapshot = models.TextField()
    language = models.CharField(max_length=10)
    status = models.CharField("Estado", max_length=20, default="pending", choices=[
        ("pending", "Pendiente"), ("contacted", "Contactado"),
        ("closed", "Cerrado")])
    notes = models.TextField("Notas internas", blank=True)
    notification_status = models.CharField("Aviso por correo", max_length=20, default="not_configured")
    panels = [FieldPanel(field, read_only=True) for field in (
        "reference", "created_at", "full_name", "email", "callsign", "message",
        "privacy_accepted", "privacy_snapshot", "language", "notification_status",
    )] + [FieldPanel("status"), FieldPanel("notes")]


    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Consulta para asociarse"
        verbose_name_plural = "Consultas para asociarse"

    def __str__(self):
        return self.full_name
