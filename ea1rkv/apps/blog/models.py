"""Blog models for EA1RKV website news and articles."""

from django.core.paginator import Paginator
from django.db import models
from django.utils import timezone

from modelcluster.contrib.taggit import ClusterTaggableManager
from modelcluster.fields import ParentalKey, ParentalManyToManyField
from taggit.models import TaggedItemBase
from wagtail.admin.panels import FieldPanel, MultiFieldPanel
from wagtail.contrib.settings.models import BaseSiteSetting, register_setting
from wagtail.fields import RichTextField, StreamField
from wagtail.models import Page
from wagtail.search import index
from wagtail.snippets.models import register_snippet

from ea1rkv.apps.base.blocks import BODY_BLOCKS


@register_snippet
class BlogCategory(models.Model):
    """Blog post category (e.g., Contests, Technical, Club News)."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    panels = [
        FieldPanel("name"),
        FieldPanel("slug"),
        FieldPanel("description"),
    ]

    class Meta:
        verbose_name = "Blog Category"
        verbose_name_plural = "Blog Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class BlogPageTag(TaggedItemBase):
    """Through model for blog post tags."""

    content_object = ParentalKey(
        "blog.BlogPage",
        on_delete=models.CASCADE,
        related_name="tagged_items",
    )


class BlogIndexPage(Page):
    """Listing page for all blog posts."""

    intro = models.TextField(blank=True, help_text="Introduction text for the blog")

    content_panels = Page.content_panels + [
        FieldPanel("intro"),
    ]

    max_count_per_parent = 1
    parent_page_types = ["home.HomePage"]
    subpage_types = ["blog.BlogPage"]

    class Meta:
        verbose_name = "Blog Index"

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        posts = (BlogPage.objects.child_of(self).live().public()
                 .select_related("header_image").prefetch_related("tags")
                 .order_by("-date", "-pk"))

        # Filter by category
        category_slug = request.GET.get("category")
        if category_slug:
            posts = posts.filter(categories__slug=category_slug)

        # Filter by tag
        tag = request.GET.get("tag")
        if tag:
            posts = posts.filter(tags__name=tag)

        context["posts"] = Paginator(posts.distinct(), 9).get_page(request.GET.get("page"))
        filters = request.GET.copy()
        filters.pop("page", None)
        context["pagination_query"] = filters.urlencode()
        context["categories"] = BlogCategory.objects.all()
        return context


class BlogPage(Page):
    """Individual blog post."""

    exclude_fields_in_copy = ["announce_telegram"]
    announce_telegram = models.BooleanField(
        "Anunciar en Telegram", default=False,
        help_text="Solo en la primera publicación de esta versión del artículo. Las actualizaciones no generan anuncios.",
    )

    comments_enabled = models.BooleanField("Permitir comentarios", default=False)
    date = models.DateField(default=timezone.now, help_text="Post publication date")
    intro = models.TextField(
        max_length=500,
        help_text="Brief summary shown in listings",
    )
    body = StreamField(BODY_BLOCKS, use_json_field=True)
    header_image = models.ForeignKey(
        "wagtailimages.Image",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    categories = ParentalManyToManyField("blog.BlogCategory", blank=True)
    tags = ClusterTaggableManager(through=BlogPageTag, blank=True)
    author_name = models.CharField(
        max_length=100,
        blank=True,
        help_text="Author name or callsign",
    )

    # Legacy fields remain stored for recovery, but are not exposed in the editor.
    content = RichTextField(
        "Contenido", blank=True,
        features=["h2", "h3", "bold", "italic", "ol", "ul", "link", "document-link", "image", "embed"],
        help_text="Escribe y da formato al texto; puedes insertar imágenes y enlaces desde la barra de herramientas.",
    )

    content_panels = Page.content_panels + [
        MultiFieldPanel(
            [
                FieldPanel("date"),
                FieldPanel("author_name"),
            ],
            heading="Post Metadata",
        ),
        FieldPanel("header_image"),
        FieldPanel("intro"),
        FieldPanel("content"),
        FieldPanel("comments_enabled"),
        FieldPanel("announce_telegram"),
        MultiFieldPanel(
            [
                FieldPanel("categories"),
                FieldPanel("tags"),
            ],
            heading="Classification",
        ),
    ]

    search_fields = Page.search_fields + [
        index.SearchField("intro"),
        index.SearchField("content"),
        index.SearchField("author_name"),
    ]

    parent_page_types = ["blog.BlogIndexPage"]
    subpage_types = []

    class Meta:
        verbose_name = "Blog Post"
        ordering = ["-date"]



    def get_context(self, request, *args, **kwargs):
        from .forms import CommentForm
        context = super().get_context(request, *args, **kwargs)
        context["comment_form"] = CommentForm()
        context["approved_comments"] = Paginator(
            self.blog_comments.filter(status="approved").order_by("created_at", "pk"), 30
        ).get_page(request.GET.get("comments_page"))
        return context

    def serve(self, request, *args, **kwargs):
        from .views import serve_blog
        return serve_blog(request, self)


class TelegramDelivery(models.Model):
    page = models.OneToOneField(BlogPage, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, default="pending", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    next_attempt = models.DateTimeField(default=timezone.now)
    attempts = models.PositiveIntegerField(default=0)
    message_id = models.BigIntegerField(null=True, blank=True)
    error = models.CharField(max_length=200, blank=True)
    chat_id = models.CharField(max_length=200)


class BlogComment(models.Model):
    page = models.ForeignKey(BlogPage, related_name="blog_comments", on_delete=models.CASCADE, verbose_name="Entrada")
    name = models.CharField("Nombre o indicativo", max_length=100)
    text = models.TextField("Comentario", max_length=3000)
    created_at = models.DateTimeField("Fecha", auto_now_add=True)
    status = models.CharField("Estado", max_length=10, default="pending", choices=[
        ("pending", "Pendiente"), ("approved", "Aprobado"), ("rejected", "Rechazado"), ("spam", "Spam")
    ], db_index=True)
    spam_since = models.DateTimeField("Marcado como spam", null=True, blank=True, db_index=True)
    spam_reason = models.CharField("Motivo del filtro", max_length=200, blank=True)
    panels = [FieldPanel("page", read_only=True), FieldPanel("name", read_only=True),
              FieldPanel("text", read_only=True), FieldPanel("spam_reason", read_only=True), FieldPanel("status")]

    def save(self, *args, **kwargs):
        if self.status == "spam" and self.spam_since is None:
            self.spam_since = timezone.now()
        elif self.status != "spam":
            self.spam_since = None
        if kwargs.get("update_fields") is not None:
            kwargs["update_fields"] = set(kwargs["update_fields"]) | {"spam_since"}
        super().save(*args, **kwargs)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Comentario del blog"
        verbose_name_plural = "Comentarios del blog"

    def __str__(self):
        return f"{self.name}: {self.text[:60]}"


from .notifications import validate_notification_emails


@register_setting
class BlogCommentSettings(BaseSiteSetting):
    notification_emails = models.TextField(
        "Destinatarios de avisos", blank=True,
        validators=[validate_notification_emails],
        help_text="Un correo por línea o separados por comas o punto y coma. "
                  "Vacío desactiva los avisos. Sólo se avisa de nuevos comentarios pendientes, no de spam.",
    )
    panels = [FieldPanel("notification_emails")]

    class Meta:
        verbose_name = "Avisos de comentarios"
