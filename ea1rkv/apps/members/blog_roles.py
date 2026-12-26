"""Only dedicated, passwordless editorial accounts can be managed by SCIM."""
from django.contrib.auth.models import Group, Permission, User
from wagtail.models import GroupPagePermission

from ea1rkv.apps.blog.models import BlogIndexPage

WRITER = "urv-blog-redactores"
EDITOR = "urv-blog-editores"
ROLES = {WRITER: ("add_page",), EDITOR: ("add_page", "change_page", "publish_page")}


def editorial_group(role):
    group, created = Group.objects.select_for_update().get_or_create(name="SCIM: " + role)
    access = Permission.objects.get(content_type__app_label="wagtailadmin", codename="access_admin")
    if created:
        group.permissions.add(access)
    elif list(group.permissions.all()) != [access] or group.collection_permissions.exists():
        raise ValueError("Unexpected group permissions")
    pages = set(BlogIndexPage.objects.values_list("pk", flat=True))
    if not pages:
        raise ValueError("No blog configured")
    grants = GroupPagePermission.objects.filter(group=group)
    grants.exclude(page_id__in=pages).delete()
    grants.exclude(permission__codename__in=ROLES[role]).delete()
    for code in ROLES[role]:
        permission = Permission.objects.get(content_type__app_label="wagtailcore",
                                            content_type__model="page", codename=code)
        for page_id in pages:
            grants.get_or_create(group=group, page_id=page_id, permission=permission)
    return group


def apply_role(identity, changed=True):
    username = "blog_" + identity.pk.hex
    if identity.user_id:
        user = User.objects.select_for_update().get(pk=identity.user_id)
        if user.username != username or user.is_superuser or user.is_staff:
            raise ValueError("Not a managed account")
    else:
        user = User(username=username)
    user.is_active = identity.active and identity.role in ROLES
    user.first_name = identity.username
    # Invalidate Django sessions on revocation or role change.
    if changed or user.has_usable_password():
        user.set_unusable_password()
    user.save()
    user.groups.set([editorial_group(identity.role)] if user.is_active else [])
    identity.user = user
    identity.save(update_fields=["user"])
