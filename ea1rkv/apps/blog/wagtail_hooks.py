from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet, IndexView

from .models import BlogComment
from .spam import maybe_purge_spam


class CommentIndexView(IndexView):
    def get_queryset(self):
        maybe_purge_spam()
        queryset = super().get_queryset()
        if not self.request.GET.get("status"):
            queryset = queryset.exclude(status="spam")
        return queryset


class BlogCommentViewSet(SnippetViewSet):
    index_view_class = CommentIndexView
    model = BlogComment
    icon = "comment"
    menu_label = "Comentarios del blog"
    menu_name = "blog_comments"
    add_to_admin_menu = True
    list_display = ["name", "page", "created_at", "status"]
    list_filter = ["status"]
    search_fields = ["name", "text"]
    inspect_view_enabled = True
    add_view_enabled = False


register_snippet(BlogCommentViewSet)
