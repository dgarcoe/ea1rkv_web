"""Private membership requests, separate from the public member directory."""
import uuid

from django.db import models
from django.utils.translation import gettext_lazy as _
from wagtail.admin.panels import FieldPanel
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting


PRIVACY_NOTICE = """Responsable: Unión de Radioafeccionados de Vigo-Val Miñor (G36783611), Rúa Camiño da Galindra 16, local 2, 36213 Vigo.
Finalidade: xestionar a condición de persoa asociada, as cotas e a participación nas actividades da asociación.
Lexitimación: a relación asociativa (art. 6.1.b RGPD) e, para as autorizacións que se marquen abaixo, o consentimento (art. 6.1.a RGPD), que se pode retirar en calquera momento.
Destinatarios: non se ceden datos a terceiros, salvo obriga legal.
Conservación: mentres se manteña a condición de persoa asociada e, despois, durante os prazos legalmente esixidos.
Dereitos: acceso, rectificación, supresión, oposición, limitación e portabilidade, escribindo a ea1rkv@ea1rkv.com. Pódese presentar reclamación ante a Axencia Española de Protección de Datos (www.aepd.es)."""

IMAGE_CONSENT = _("Autorizo a publicación da miña imaxe en fotografías e vídeos das actividades da asociación, na súa web e nas súas redes sociais.")
DIRECTORY_CONSENT = _("Autorizo que o meu nome e indicativo figuren nas listaxes e publicacións da asociación.")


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
    address = models.CharField(_("Dirección"), max_length=250, blank=True)
    phone = models.CharField(_("Teléfono"), max_length=30, blank=True)
    identity_number = models.CharField(_("DNI / NIE"), max_length=30, blank=True)
    image_consent = models.BooleanField(IMAGE_CONSENT, default=False)
    directory_consent = models.BooleanField(DIRECTORY_CONSENT, default=False)
    authorizations_snapshot = models.TextField(blank=True)
    email_verification = models.CharField("Verificación del correo", max_length=20, default="legacy", choices=[
        ("legacy", "Anterior: sin verificar"), ("pending", "Pendiente de confirmar"), ("confirmed", "Confirmado")], db_index=True)
    email_confirmed_at = models.DateTimeField("Correo confirmado el", null=True, blank=True)
    confirmation_nonce = models.UUIDField(default=uuid.uuid4, editable=False)
    confirmation_status = models.CharField("Envío de confirmación", max_length=20, default="not_sent")
    site = models.ForeignKey("wagtailcore.Site", null=True, blank=True, on_delete=models.SET_NULL)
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
        "address", "phone", "identity_number", "image_consent", "directory_consent",
        "authorizations_snapshot", "email_verification", "email_confirmed_at", "confirmation_status",
        "privacy_accepted", "privacy_snapshot", "language", "notification_status",
    )] + [FieldPanel("status"), FieldPanel("notes")]


    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Consulta para asociarse"
        verbose_name_plural = "Consultas para asociarse"

    def __str__(self):
        return self.full_name
