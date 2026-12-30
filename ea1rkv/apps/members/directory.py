"""Board-only Authentik operations; SCIM remains the source of local identities."""
import re
from urllib.parse import urlsplit
from uuid import UUID

import requests
from django import forms
from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.shortcuts import redirect
from django.views.decorators.debug import sensitive_variables

from .models import DirectoryEvent, MemberIdentity, BlogIdentity


class Problem(Exception):
    pass


class Account(forms.Form):
    username = forms.RegexField(r"^[A-Za-z0-9._@+-]+$", max_length=150)
    name = forms.CharField(max_length=150)
    email = forms.EmailField()


def configured():
    groups = settings.CLUB_DIRECTORY_GROUPS
    try:
        ids = {str(UUID(value)) for value in groups.values()}
        base = urlsplit(settings.CLUB_DIRECTORY_URL)
        return (base.scheme == "https" and base.hostname and not base.username
                and not base.query and not base.fragment and len(ids) == 4
                and settings.CLUB_DIRECTORY_TOKEN not in
                ("", settings.MEMBER_SCIM_TOKEN, settings.BLOG_SCIM_TOKEN))
    except ValueError:
        return False


@sensitive_variables()
def api(path, body=None, **params):
    try:
        response = requests.request(
            "GET" if body is None else "POST",
            settings.CLUB_DIRECTORY_URL + "/api/v3/core/" + path,
            headers={"Authorization": "Bearer " + settings.CLUB_DIRECTORY_TOKEN},
            params=params, json=body, timeout=(3, 5), allow_redirects=False,
        )
        if response.status_code not in (200, 201, 204):
            raise Problem("conflict" if response.status_code in (400, 409) else "unavailable")
        return response.json() if response.content else {}
    except (requests.RequestException, ValueError):
        raise Problem("unavailable") from None


def lookup(field, value):
    data = api("users/", search=value, page_size=100)
    if data["pagination"]["count"] != len(data["results"]):
        raise Problem("conflict")
    return [u for u in data["results"] if (u[field] or "").casefold() == value.casefold()]


def check(user, actor):
    if (not re.fullmatch("[a-f0-9]{64}", user["uid"]) or user["uid"] == actor.uid
            or user["uid"] in settings.CLUB_BOARD_UIDS or user["is_superuser"]
            or not user["is_active"] or user["type"] not in ("internal", "external")
            or type(user["pk"]) is not int):
        raise Problem("protected")
    return user


def run(actor, action, uid, operation):
    event = DirectoryEvent.objects.create(actor=actor, target_uid=uid, action=action)
    try:
        result = operation()
        if action == "create":
            event.target_uid = result["uid"]
        event.result = "ok"
        return result
    finally:
        if event.result == "pending":
            event.result = "failed"
        event.save()


def create(actor, fields):
    if lookup("username", fields["username"]) or lookup("email", fields["email"]):
        raise Problem("duplicate")
    group = settings.CLUB_DIRECTORY_GROUPS["member"]
    validate_group(group)
    user = run(actor, "create", "", lambda: api("users/", {
        **fields, "groups": [group], "type": "internal", "is_active": True,
    }))
    return check(user, actor)


def validate_group(group):
    info = api(f"groups/{group}/")
    if info["is_superuser"] or info.get("parents"):
        raise Problem("protected")
    if info.get("parent"):
        raise Problem("protected")


def change(actor, user, action, role):
    groups = settings.CLUB_DIRECTORY_GROUPS
    if role not in groups or action not in ("add", "remove"):
        raise Problem("conflict")
    group = groups[role]
    validate_group(group)
    if (group in user["groups"]) != (action == "remove"):
        raise Problem("conflict")
    run(actor, action + "_" + role, user["uid"], lambda: api(
        f"groups/{group}/{action}_user/", {"pk": user["pk"]}))
    updated = check(api(f"users/{user['pk']}/"), actor)
    if updated["uid"] != user["uid"] or (group in updated["groups"]) != (action == "add"):
        raise Problem("pending")
    return updated


def invitation(user):
    url = settings.CLUB_ACTIVATION_URL
    if not url.startswith("https://") or not user["email"]:
        raise Problem("mail_error")
    try:
        sent = send_mail("EA1RKV · Activa tu cuenta",
                         f"Hola {user['name']},\n\nTu usuario es {user['username']}. "
                         f"Para establecer tu contraseña solicita un enlace personal en {url}\n"
                         "Si ya tienes contraseña, puedes seguir utilizándola.",
                         settings.DEFAULT_FROM_EMAIL, [user["email"]], fail_silently=False)
    except Exception:
        raise Problem("mail_error") from None
    if not sent:
        raise Problem("mail_error")


def directory(request, actor, ctx):
    if not configured():
        ctx["issue"] = "config"
        return
    data = request.POST
    action = data.get("operation")
    form = Account(data if action == "create" else None)
    ctx["account"] = form
    for key, field in form.fields.items():
        field.label = ctx["t"].get(key, key)
        field.widget.attrs["class"] = "form-control"
    ctx["events"] = DirectoryEvent.objects.select_related("actor").order_by("-pk")[:10]
    try:
        if request.method == "GET":
            last = request.session.pop("directory_result", None)
            if last and last[2] == actor.uid:
                user = check(api(f"users/{last[0]}/"), actor)
                if user["uid"] != last[1]:
                    raise Problem("conflict")
                display(ctx, actor, user)
                ctx["done"] = last[3] != "find"
            return
        if action == "create" and form.is_valid():
            user = create(actor, form.cleaned_data)
        elif action == "find":
            name = data.get("username", "").strip()
            matches = lookup("username", name) if name and len(name) <= 150 else []
            if len(matches) != 1:
                raise Problem("missing")
            user = check(matches[0], actor)
        elif action in ("add", "remove", "invite", "refresh"):
            pk, uid, owner = signing.loads(data.get("target", ""), salt="club-directory", max_age=600)
            if owner != actor.uid:
                raise Problem("protected")
            user = check(api(f"users/{pk}/"), actor)
            if user["uid"] != uid:
                raise Problem("conflict")
            if action == "invite":
                if settings.CLUB_DIRECTORY_GROUPS["member"] not in user["groups"]:
                    raise Problem("protected")
                run(actor, action, uid, lambda: invitation(user))
            elif action != "refresh":
                user = change(actor, user, action, data.get("role"))
        else:
            return
        if action != "refresh":
            request.session["directory_result"] = [user["pk"], user["uid"], actor.uid, action]
            return redirect("portal_section", section="directory")
        display(ctx, actor, user)
    except Problem as exc:
        ctx["issue"] = str(exc)
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        ctx["issue"] = "unavailable"


def display(ctx, actor, user):
    groups = settings.CLUB_DIRECTORY_GROUPS
    ctx["target"] = signing.dumps([user["pk"], user["uid"], actor.uid], salt="club-directory")
    ctx["person"] = user
    ctx["roles"] = [(role, ctx["t"][role], group in user["groups"]) for role, group in groups.items()]
    ctx["can_invite"] = groups["member"] in user["groups"] and settings.CLUB_ACTIVATION_URL
    lookup_key = {"issuer": settings.MEMBER_SCIM_ISSUER, "uid": user["uid"]}
    identity = MemberIdentity.objects.filter(**lookup_key, active=True).first()
    ctx["synced"] = bool(identity) == (groups["member"] in user["groups"])
    ctx["needs_profile"] = identity and not hasattr(identity, "clubprofile")
    blog = BlogIdentity.objects.filter(**lookup_key, active=True).first()
    expected = ("urv-blog-editores" if groups["editor"] in user["groups"] else
                "urv-blog-redactores" if groups["writer"] in user["groups"] else "")
    ctx["blog_synced"] = (blog.role if blog else "") == expected
