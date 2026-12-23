"""Private membership requests, separate from the public member directory."""
import uuid
import re

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from django.db import models
from django.utils.translation import gettext_lazy as _
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting


PRIVACY_NOTICE = """Responsable: Unión de Radioafeccionados de Vigo-Val Miñor (G36783611), Rúa Camiño da Galindra 16, local 2, 36213 Vigo.
Finalidade: xestionar a condición de persoa asociada, as cotas e a participación nas actividades da asociación.
Lexitimación: a relación asociativa (art. 6.1.b RGPD) e, para as autorizacións que se marquen abaixo, o consentimento (art. 6.1.a RGPD), que se pode retirar en calquera momento.
Destinatarios: non se ceden datos a terceiros, salvo obriga legal.
Conservación: mentres se manteña a condición de persoa asociada e, despois, durante os prazos legalmente esixidos.
Dereitos: acceso, rectificación, supresión, oposición, limitación e portabilidade, escribindo a ea1rkv@ea1rkv.com. Pódese presentar reclamación ante a Axencia Española de Protección de Datos (www.aepd.es)."""

IMAGE_CONSENT = _("Autorizo a publicación da miña imaxe en fotografías e vídeos das actividades da asociación, na súa web e nas súas redes sociais.")
DIRECTORY_CONSENT = _("Autorizo que o meu nome e indicativo figuren nas listaxes e publicacións da asociación.")


def parse_notification_emails(value):
    addresses = []
    seen = set()
    for address in re.split(r"[\n\r,;]+", value or ""):
        address = address.strip()
        if not address:
            continue
        validate_email(address)
        if address.casefold() not in seen:
            seen.add(address.casefold())
            addresses.append(address)
    return addresses


def validate_notification_emails(value):
    parse_notification_emails(value)


def validate_email_subject(value):
    if "\r" in value or "\n" in value:
        raise ValidationError("El asunto debe ocupar una sola línea.")


@register_setting
class MembershipSettings(BaseSiteSetting):
    notification_email = models.TextField("Correos para avisos de solicitudes", blank=True,
        validators=[validate_notification_emails],
        help_text="Una dirección por línea. También admite comas o punto y coma. Vacío: no enviar avisos al club.")
    privacy_notice = models.TextField("Protección de datos (galego)", default=PRIVACY_NOTICE)
    join_label_es = models.CharField("Texto del botón de acceso al formulario", max_length=40, default="Asóciate")
    title_es = models.TextField('Título', default='Hazte socio')
    lead_es = models.TextField('Presentación', default='Comparte tu afición por la radio con nosotros. No necesitas tener indicativo para solicitar el alta.')
    instructions_es = models.TextField('Instrucciones', default='Completa tu solicitud para que la revise el radioclub. El envío no implica la admisión automática.')
    submit_label_es = models.TextField('Botón de envío', default='Enviar solicitud')
    image_label_es = models.TextField('Autorización de imagen', default='Autorizo la publicación de mi imagen en fotografías y vídeos de las actividades de la asociación, en su web y en sus redes sociales.')
    directory_label_es = models.TextField('Autorización de nombre e indicativo', default='Autorizo que mi nombre e indicativo figuren en los listados y publicaciones de la asociación.')
    privacy_label_es = models.TextField('Casilla de lectura de privacidad', default='He leído la información de protección de datos.')
    optional_note_es = models.TextField('Nota de autorizaciones opcionales', default='Las autorizaciones de imagen y publicación del nombre son opcionales. Puedes dejarlas sin marcar.')
    privacy_notice_es = models.TextField("Protección de datos", default='Responsable: Unión de Radioafeccionados de Vigo-Val Miñor (G36783611), Rúa Camiño da Galindra 16, local 2, 36213 Vigo.\nFinalidad: gestionar la condición de persona asociada, las cuotas y la participación en las actividades de la asociación.\nLegitimación: la relación asociativa (art. 6.1.b RGPD) y, para las autorizaciones que se marquen abajo, el consentimiento (art. 6.1.a RGPD), que se puede retirar en cualquier momento.\nDestinatarios: no se ceden datos a terceros, salvo obligación legal.\nConservación: mientras se mantenga la condición de persona asociada y, después, durante los plazos legalmente exigidos.\nDerechos: acceso, rectificación, supresión, oposición, limitación y portabilidad, escribiendo a ea1rkv@ea1rkv.com. Se puede presentar reclamación ante la Agencia Española de Protección de Datos (www.aepd.es).')
    join_label_gl = models.CharField("Texto del botón de acceso al formulario", max_length=40, default="Asóciate")
    title_gl = models.TextField('Título', default='Faite socio')
    lead_gl = models.TextField('Presentación', default='Comparte a túa afección pola radio connosco. Non precisas ter indicativo para solicitar a alta.')
    instructions_gl = models.TextField('Instrucciones', default='Completa a túa solicitude para que a revise o radioclub. O envío non implica a admisión automática.')
    submit_label_gl = models.TextField('Botón de envío', default='Enviar solicitude')
    image_label_gl = models.TextField('Autorización de imagen', default='Autorizo a publicación da miña imaxe en fotografías e vídeos das actividades da asociación, na súa web e nas súas redes sociais.')
    directory_label_gl = models.TextField('Autorización de nombre e indicativo', default='Autorizo que o meu nome e indicativo figuren nas listaxes e publicacións da asociación.')
    privacy_label_gl = models.TextField('Casilla de lectura de privacidad', default='Lin a información de protección de datos.')
    optional_note_gl = models.TextField('Nota de autorizaciones opcionales', default='As autorizacións de imaxe e publicación do nome son opcionais. Podes deixalas sen marcar.')
    join_label_en = models.CharField("Texto del botón de acceso al formulario", max_length=40, default="Join the club")
    title_en = models.TextField('Título', default='Join the club')
    lead_en = models.TextField('Presentación', default='Share your enthusiasm for radio with us. You do not need a callsign to apply.')
    instructions_en = models.TextField('Instrucciones', default='Complete your application for the radio club to review. Submission does not mean automatic admission.')
    submit_label_en = models.TextField('Botón de envío', default='Submit application')
    image_label_en = models.TextField('Autorización de imagen', default="I authorise publication of my image in photographs and videos of the association's activities on its website and social media.")
    directory_label_en = models.TextField('Autorización de nombre e indicativo', default="I authorise inclusion of my name and callsign in the association's lists and publications.")
    privacy_label_en = models.TextField('Casilla de lectura de privacidad', default='I have read the data protection information.')
    optional_note_en = models.TextField('Nota de autorizaciones opcionales', default='Permission to publish your image and name is optional. You may leave these boxes unchecked.')
    privacy_notice_en = models.TextField("Protección de datos", default='Controller: Unión de Radioafeccionados de Vigo-Val Miñor (G36783611), Rúa Camiño da Galindra 16, local 2, 36213 Vigo.\nPurpose: to manage membership, fees and participation in the association’s activities.\nLegal basis: the membership relationship (Article 6(1)(b) GDPR) and, for the authorisations selected below, consent (Article 6(1)(a) GDPR), which may be withdrawn at any time.\nRecipients: data will not be disclosed to third parties unless required by law.\nRetention: for the duration of membership and subsequently for the legally required periods.\nRights: access, rectification, erasure, objection, restriction and portability, by writing to ea1rkv@ea1rkv.com. You may lodge a complaint with the Spanish Data Protection Agency (www.aepd.es).')
    confirmation_subject_es = models.CharField("Asunto del correo de confirmación", max_length=200, default='Confirma tu correo para EA1RKV', validators=[validate_email_subject])
    confirmation_body_es = models.TextField("Texto del correo de confirmación", default='Gracias por tu interés en la Unión de Radioafeccionados de Vigo-Val Miñor. Hemos recibido tu solicitud. Tras confirmar tu correo, el radioclub podrá revisarla y ponerse en contacto contigo. Esto no implica el alta automática como socio.', help_text="Texto plano. Puedes añadir información y enlaces sobre los servicios. El enlace de confirmación y su caducidad se añaden automáticamente.")
    confirmation_subject_gl = models.CharField("Asunto del correo de confirmación", max_length=200, default='Confirma o teu correo para EA1RKV', validators=[validate_email_subject])
    confirmation_body_gl = models.TextField("Texto del correo de confirmación", default='Grazas polo teu interese na Unión de Radioafeccionados de Vigo-Val Miñor. Recibimos a túa solicitude. Tras confirmar o teu correo, o radioclub poderá revisala e poñerse en contacto contigo. Isto non implica a alta automática como socio.', help_text="Texto plano. Puedes añadir información y enlaces sobre los servicios. El enlace de confirmación y su caducidad se añaden automáticamente.")
    confirmation_subject_en = models.CharField("Asunto del correo de confirmación", max_length=200, default='Confirm your email for EA1RKV', validators=[validate_email_subject])
    confirmation_body_en = models.TextField("Texto del correo de confirmación", default='Thank you for your interest in Unión de Radioafeccionados de Vigo-Val Miñor. We have received your application. After you confirm your email, the radio club can review it and contact you. This does not automatically grant membership.', help_text="Texto plano. Puedes añadir información y enlaces sobre los servicios. El enlace de confirmación y su caducidad se añaden automáticamente.")
    welcome_subject_es = models.CharField("Asunto de bienvenida", max_length=200, default="EA1RKV: solicitud recibida", validators=[validate_email_subject])
    welcome_body_es = models.TextField("Texto de bienvenida", default="Gracias por tu interés en el radioclub. Hemos recibido tu solicitud y nos pondremos en contacto contigo. La admisión no es automática.")
    welcome_subject_gl = models.CharField("Asunto de bienvenida", max_length=200, default="EA1RKV: solicitude recibida", validators=[validate_email_subject])
    welcome_body_gl = models.TextField("Texto de bienvenida", default="Grazas polo teu interese no radioclub. Recibimos a túa solicitude e poñerémonos en contacto contigo. A admisión non é automática.")
    welcome_subject_en = models.CharField("Asunto de bienvenida", max_length=200, default="EA1RKV: application received", validators=[validate_email_subject])
    welcome_body_en = models.TextField("Texto de bienvenida", default="Thank you for your interest in our radio club. We have received your application and will contact you. Membership is not automatic.")
    require_confirmation = models.BooleanField("Exigir doble confirmación por correo", default=False,
        help_text="Si se activa, el solicitante recibe un enlace de verificación en lugar de la bienvenida. El aviso al club es inmediato en ambos casos.")
    panels = [FieldPanel("notification_email"), FieldPanel("require_confirmation"),
        MultiFieldPanel([FieldPanel(name) for name in ['join_label_es', 'title_es', 'lead_es', 'instructions_es', 'submit_label_es', 'image_label_es', 'directory_label_es', 'privacy_label_es', 'optional_note_es', 'privacy_notice_es', 'welcome_subject_es', 'welcome_body_es', 'confirmation_subject_es', 'confirmation_body_es']], heading='Español'),
        MultiFieldPanel([FieldPanel(name) for name in ['join_label_gl', 'title_gl', 'lead_gl', 'instructions_gl', 'submit_label_gl', 'image_label_gl', 'directory_label_gl', 'privacy_label_gl', 'optional_note_gl', 'privacy_notice', 'welcome_subject_gl', 'welcome_body_gl', 'confirmation_subject_gl', 'confirmation_body_gl']], heading='Galego'),
        MultiFieldPanel([FieldPanel(name) for name in ['join_label_en', 'title_en', 'lead_en', 'instructions_en', 'submit_label_en', 'image_label_en', 'directory_label_en', 'privacy_label_en', 'optional_note_en', 'privacy_notice_en', 'welcome_subject_en', 'welcome_body_en', 'confirmation_subject_en', 'confirmation_body_en']], heading='English'),
    ]

    def notification_recipients(self):
        return parse_notification_emails(self.notification_email)

    def confirmation_copy(self, language):
        code = (language or "es").split("-")[0]
        if code not in ("es", "gl", "en"):
            code = "es"
        return getattr(self, "confirmation_subject_" + code), getattr(self, "confirmation_body_" + code)

    def public_copy(self, language):
        code = (language or "es").split("-")[0]
        if code not in ("es", "gl", "en"):
            code = "es"
        keys = ("title", "lead", "instructions", "submit_label", "image_label", "directory_label", "privacy_label", "optional_note")
        result = {key: getattr(self, f"{key}_{code}") for key in keys}
        result["privacy_notice"] = self.privacy_notice if code == "gl" else getattr(self, f"privacy_notice_{code}")
        return result


    class Meta:
        verbose_name = "Información para nuevos socios"


from django import forms
from wagtail.admin.forms import WagtailAdminModelForm


class ApplicationReviewForm(WagtailAdminModelForm):
    retry_mail = forms.BooleanField(required=False, label="Reintentar envíos fallidos o aviso sin configurar al guardar")


class MembershipApplication(models.Model):
    base_form_class = ApplicationReviewForm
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
        ("not_required", "No exigida"), ("legacy", "Anterior: sin verificar"), ("pending", "Pendiente de confirmar"), ("confirmed", "Confirmado")], db_index=True)
    email_confirmed_at = models.DateTimeField("Correo confirmado el", null=True, blank=True)
    confirmation_nonce = models.UUIDField(default=uuid.uuid4, editable=False)
    confirmation_status = models.CharField("Correo al solicitante", max_length=20, default="not_sent")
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
    )] + [FieldPanel("status"), FieldPanel("notes"), FieldPanel("retry_mail")]


    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Consulta para asociarse"
        verbose_name_plural = "Consultas para asociarse"

    def __str__(self):
        return self.full_name
