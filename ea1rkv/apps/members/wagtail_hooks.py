from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet

from .models import MemberDownloadEmail
from .applications import MembershipApplication
from django.contrib.auth import get_user_model
from wagtail.permission_policies.base import BasePermissionPolicy


class MembershipAdminPolicy(BasePermissionPolicy):
    def user_has_permission(self, user, action):
        return user.is_active and user.is_superuser and action != "add"

    def users_with_any_permission(self, actions):
        if any(action != "add" for action in actions):
            return get_user_model().objects.filter(is_active=True, is_superuser=True)
        return get_user_model().objects.none()


class MemberDownloadEmailViewSet(SnippetViewSet):
    model = MemberDownloadEmail
    icon = "mail"
    menu_label = "Correos de descargas"
    menu_name = "member_download_emails"
    list_display = [
        "email",
        "first_download_at",
        "last_download_at",
        "download_count",
        "last_document",
    ]
    list_export = list_display
    export_filename = "correos-descargas-socios"
    search_fields = ["email", "last_document"]
    inspect_view_enabled = True
    add_view_enabled = False
    edit_view_enabled = False


register_snippet(MemberDownloadEmailViewSet)


class MembershipApplicationViewSet(SnippetViewSet):
    model = MembershipApplication
    permission_policy = MembershipAdminPolicy(MembershipApplication)
    icon = "user"
    menu_label = "Consultas para asociarse"
    menu_name = "membership_applications"
    add_to_admin_menu = True
    list_display = ["full_name", "created_at", "email_verification", "status", "notification_status"]
    list_filter = ["email_verification", "status", "notification_status"]
    search_fields = ["full_name", "email", "callsign"]
    inspect_view_enabled = True
    add_view_enabled = False


register_snippet(MembershipApplicationViewSet)
