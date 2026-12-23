from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from django.conf.global_settings import LANGUAGES
from django.db.models import Prefetch
from django.utils.translation import get_language_info
from modelcluster.fields import ParentalKey
from modelcluster.models import ClusterableModel
from wagtail.admin.forms import WagtailAdminModelForm
from wagtail.models import Orderable
from wagtail.admin.panels import FieldPanel, MultiFieldPanel, InlinePanel
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet

KINDS = {
    "document": ("Documentos", "Documentos", "Documents"),
    "software": ("Software y aplicaciones", "Software e aplicacións", "Software and apps"),
    "web": ("Páginas web", "Páxinas web", "Websites"),
    "video": ("Vídeos", "Vídeos", "Videos"),
    "tool": ("Herramientas y calculadoras", "Ferramentas e calculadoras", "Tools and calculators"),
}
SECTION_NAMES = {
    **KINDS,
    "document": ("Documentación y manuales", "Documentación e manuais", "Documentation and manuals"),
    "web": ("Páginas web de interés", "Páxinas web de interese", "Useful websites"),
    "video": ("Vídeos y tutoriales", "Vídeos e titoriais", "Videos and tutorials"),
}
LABELS = {
    "all": ("Todos", "Todos", "All"),
    "search": ("Buscar recursos", "Buscar recursos", "Search resources"),
    "topics": ("Todas las temáticas", "Todas as temáticas", "All topics"),
    "reset": ("Limpiar filtros", "Limpar filtros", "Clear filters"),
    "source": ("Fuente", "Fonte", "Source"),
    "open": ("Abrir recurso", "Abrir recurso", "Open resource"),
    "save": ("Descargar", "Descargar", "Download"),
    "featured": ("Destacado", "Destacado", "Featured"),
    "results": ("Resultados", "Resultados", "Results"),
    "empty": ("No hay coincidencias.", "Non hai coincidencias.", "No matching resources."),
}
http_only = URLValidator(schemes=["http", "https"])


@register_snippet
class ResourceTopic(models.Model):
    name = models.CharField("Español", max_length=90, unique=True)
    name_gl = models.CharField("Galego", max_length=90, blank=True)
    name_en = models.CharField("English", max_length=90, blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Temática de recursos"
        verbose_name_plural = "Temáticas de recursos"

    def __str__(self):
        return self.name


class ResourceForm(WagtailAdminModelForm):
    def clean(self):
        data = super().clean()
        self.instance._has_versions = any(
            form.is_valid() and form.cleaned_data.get("document") and not form.cleaned_data.get("DELETE")
            for form in self.formsets["versions"].forms
        )
        if not (data.get("url") or data.get("document") or self.instance._has_versions):
            self.add_error("url", "Selecciona un archivo o indica la URL del recurso.")
        return data

    def is_valid(self):
        valid = super().is_valid()
        if not valid:
            return False
        seen = set()
        if self.cleaned_data.get("document") and self.cleaned_data.get("document_language"):
            seen.add(self.cleaned_data["document_language"])
        for form in self.formsets["versions"].forms:
            data = form.cleaned_data
            if not data or data.get("DELETE"):
                continue
            if data["language"] in seen:
                form.add_error("language", "Ya hay un archivo en este idioma.")
                valid = False
            else:
                seen.add(data["language"])
        return valid


class Resource(ClusterableModel):
    base_form_class = ResourceForm
    document_language = models.CharField("Idioma del archivo principal", max_length=20, choices=LANGUAGES, blank=True,
                                         help_text="Déjalo vacío si el archivo es multilingüe o no tiene idioma.")
    title = models.CharField("Título", max_length=200)
    description = models.TextField("Comentario o descripción", blank=True)
    title_gl = models.CharField("Título en galego", max_length=200, blank=True)
    description_gl = models.TextField("Comentario en galego", blank=True)
    title_en = models.CharField("Título en inglés", max_length=200, blank=True)
    description_en = models.TextField("Comentario en inglés", blank=True)
    kind = models.CharField("Tipo", max_length=16, choices=[(k,v[0]) for k,v in KINDS.items()])
    topics = models.ManyToManyField(ResourceTopic, blank=True, verbose_name="Temáticas")
    source = models.CharField("Autor o fuente", max_length=200, blank=True)
    source_url = models.URLField("URL de la fuente original", max_length=1000, blank=True, validators=[http_only])
    url = models.URLField("URL del recurso", max_length=1000, blank=True, validators=[http_only])
    document = models.ForeignKey("wagtaildocs.Document", verbose_name="Archivo", blank=True, null=True, on_delete=models.PROTECT)
    cover = models.ForeignKey("wagtailimages.Image", verbose_name="Portada", blank=True, null=True, on_delete=models.SET_NULL)
    featured = models.BooleanField("Destacado", default=False)
    position = models.PositiveIntegerField("Orden", default=100, help_text="Los números menores aparecen primero dentro de cada grupo.")
    visible = models.BooleanField(
        "Publicación", default=True,
        choices=[(True, "Automática según el idioma de los archivos"), (False, "Oculto")],
        help_text="Los documentos solo aparecen en su idioma. Los archivos sin idioma y los recursos con solo URL aparecen en todas las lenguas.",
    )
    panels = [
        FieldPanel("title"), FieldPanel("kind"), FieldPanel("description"),
        FieldPanel("document"), FieldPanel("document_language"),
        InlinePanel("versions", label="Versión del documento", heading="Otros idiomas"),
        FieldPanel("url"), FieldPanel("cover"),
        FieldPanel("source"), FieldPanel("source_url"),
        FieldPanel("topics", widget=forms.CheckboxSelectMultiple),
        MultiFieldPanel([FieldPanel(n) for n in ("title_gl","description_gl","title_en","description_en")],
                        heading="Traducciones opcionales (si faltan se usa el español)"),
        FieldPanel("featured"), FieldPanel("position"), FieldPanel("visible"),
    ]

    class Meta:
        ordering = ["-featured", "position", "title", "pk"]
        verbose_name = "Recurso"
        verbose_name_plural = "Recursos"

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        if self.document_language and not self.document_id:
            raise ValidationError({"document_language": "Selecciona primero el archivo principal."})
        if not self.url and not self.document_id and not (self.pk and self.versions.exists()) and not getattr(self, "_has_versions", False):
            raise ValidationError("Selecciona un archivo o indica la URL del recurso.")


class ResourceVersion(Orderable):
    resource = ParentalKey(Resource, related_name="versions", on_delete=models.CASCADE)
    language = models.CharField("Idioma", max_length=20, choices=LANGUAGES)
    document = models.ForeignKey("wagtaildocs.Document", verbose_name="Archivo traducido", on_delete=models.PROTECT)
    panels = [FieldPanel("language"), FieldPanel("document")]


class ResourceAdmin(SnippetViewSet):
    model = Resource
    menu_label = "Biblioteca de recursos"
    menu_name = "resource_library"
    add_to_admin_menu = True
    icon = "folder-open-inverse"
    list_display = ["title", "kind", "visible", "featured", "position"]
    list_filter = ["kind", "visible", "featured", "topics"]
    search_fields = ["title", "title_gl", "title_en", "source"]


register_snippet(ResourceAdmin)


def library_context(code):
    index = {"gl": 1, "en": 2}.get(code, 0)
    def local(obj, field):
        return getattr(obj, f"{field}_{code}", "") or getattr(obj, field)

    resources = []
    candidates = Resource.objects.filter(visible=True).select_related("cover", "document").prefetch_related(
        "topics", Prefetch("versions", queryset=ResourceVersion.objects.select_related("document"),
                           to_attr="all_versions")
    )
    groups = {key: [] for key in KINDS}
    topics = {}
    for item in candidates:
        files = [(v.language, v.document) for v in item.all_versions if v.language == code]
        if item.document_id and item.document_language in ("", code):
            files.append((item.document_language, item.document))
        if not files and (item.document_id or item.all_versions or not item.url):
            continue
        resources.append(item)
        groups[item.kind].append(item)
        item.heading = local(item, "title")
        item.comment = local(item, "description")
        item.category = KINDS[item.kind][index]
        item.tags = {t.pk: local(t, "name") for t in item.topics.all()}
        topics.update(item.tags)
        default = ("Original", "Orixinal", "Original")[index]
        item.files = [
            (language, get_language_info(language)["name_local"] if language else default, doc)
            for language, doc in files
        ]
    return {
        "resources": resources,
        "sections": [(key, SECTION_NAMES[key][index], items)
                     for key, items in groups.items() if items],
        "topics": sorted(topics.items(), key=lambda t: t[1].casefold()),
        "types": [(key, names[index]) for key, names in KINDS.items()],
        "labels": {key: names[index] for key, names in LABELS.items()},
    }
