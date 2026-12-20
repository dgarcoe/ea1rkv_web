from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet

KINDS = {
    "document": ("Documentos", "Documentos", "Documents"),
    "software": ("Software y aplicaciones", "Software e aplicacións", "Software and apps"),
    "web": ("Páginas web", "Páxinas web", "Websites"),
    "video": ("Vídeos", "Vídeos", "Videos"),
    "tool": ("Herramientas y calculadoras", "Ferramentas e calculadoras", "Tools and calculators"),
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


class Resource(models.Model):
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
    visible = models.BooleanField("Mostrar en los tres idiomas al guardar", default=False)
    panels = [
        FieldPanel("title"), FieldPanel("kind"), FieldPanel("description"),
        FieldPanel("document"), FieldPanel("url"), FieldPanel("cover"),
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
        if not self.url and not self.document_id:
            raise ValidationError("Selecciona un archivo o indica la URL del recurso.")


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

    resources = list(Resource.objects.filter(visible=True).select_related("cover", "document").prefetch_related("topics"))
    topics = {}
    for item in resources:
        item.heading = local(item, "title")
        item.comment = local(item, "description")
        item.category = KINDS[item.kind][index]
        item.tags = {t.pk: local(t, "name") for t in item.topics.all()}
        topics.update(item.tags)
    return {
        "resources": resources,
        "topics": sorted(topics.items(), key=lambda t: t[1].casefold()),
        "types": [(key, names[index]) for key, names in KINDS.items()],
        "labels": {key: names[index] for key, names in LABELS.items()},
    }
