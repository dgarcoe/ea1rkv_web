"""Small user-only SCIM endpoint for the club's dedicated Authentik provider."""
import json
import re
import secrets
from uuid import UUID

from django.conf import settings
from django.core.exceptions import RequestDataTooBig, ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.http import HttpResponse, JsonResponse
from django.urls import re_path
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt

from .models import MemberIdentity

CORE = "urn:ietf:params:scim:schemas:core:2.0:"
MSG = "urn:ietf:params:scim:api:messages:2.0:"
USER = CORE + "User"


def reply(data, status=200):
    return JsonResponse(data, status=status, content_type="application/scim+json")


def error(status, detail):
    return reply({"schemas": [MSG + "Error"], "status": str(status), "detail": detail}, status)


def resource(member):
    return {
        "schemas": [USER], "id": str(member.pk), "externalId": member.uid,
        "userName": member.username, "active": member.active,
        "emails": [{"value": member.email, "primary": True}] if member.email else [],
        "meta": {"resourceType": "User"},
    }


def listing(items, total, start=1):
    return reply({
        "schemas": [MSG + "ListResponse"], "Resources": items,
        "totalResults": total, "startIndex": start, "itemsPerPage": len(items),
    })


def users(query, params):
    if "filter" in params:
        match = re.fullmatch(r'(externalId|userName)\s+eq\s+"([^"]+)"',
                             params["filter"].strip(), re.I)
        if not match:
            return error(400, "Unsupported filter")
        key = "uid" if match[1].lower() == "externalid" else "username__iexact"
        query = query.filter(**{key: match[2]})
    start = max(1, int(params.get("startIndex", 1)))
    count = min(100, max(0, int(params.get("count", 100))))
    total = query.count()
    page = query.order_by("pk")[start - 1:start - 1 + count] if start <= total else []
    return listing([resource(m) for m in page], total, start)


def attributes(data):
    uid = data["externalId"]
    name = data["userName"].strip()
    active = data["active"]
    emails = data.get("emails", [])
    if not isinstance(emails, list):
        raise ValueError
    email = next((e for e in emails if e.get("primary") is True),
                 emails[0] if emails else {}).get("value", "").strip()
    if email:
        validate_email(email)
    if (not re.fullmatch("[0-9a-f]{64}", uid) or not name or len(name) > 150
            or not isinstance(active, bool) or "\x00" in name):
        raise ValueError
    return dict(uid=uid, username=name, active=active, email=email)


def patch_active(data):
    operations = data["Operations"]
    if not isinstance(operations, list) or not operations:
        raise ValueError
    for op in operations:
        if op["op"].lower() not in ("replace", "add"):
            raise ValueError
        value = op["value"]
        if not op.get("path") and isinstance(value, dict) and set(value) == {"active"}:
            value = value["active"]
        elif op.get("path", "").lower() != "active":
            raise ValueError
        if not isinstance(value, bool):
            raise ValueError
    return value


@transaction.atomic
def sync(request, query, pk):
    method = request.method
    data = {} if method == "DELETE" else json.loads(request.body)
    if not isinstance(data, dict):
        raise ValueError
    if not pk:
        fields = attributes(data)
        member, created = query.select_for_update().get_or_create(
            issuer=settings.MEMBER_SCIM_ISSUER, uid=fields["uid"], defaults=fields
        )
        if not created and any(getattr(member, k) != v for k, v in fields.items()):
            return error(409, "Existing identity; use PUT")
        result = reply(resource(member), 201 if created else 200)
        result["Location"] = request.build_absolute_uri(request.path.rstrip("/") + "/" + str(member.pk))
        return result

    member = query.select_for_update().get(pk=UUID(pk))
    was_active = member.active
    if method == "PUT":
        fields = attributes(data)
        if fields["uid"] != member.uid:
            return error(409, "Immutable externalId")
        member.username = fields["username"]
        member.email = fields["email"]
        member.active = fields["active"]
    else:
        member.active = False if method == "DELETE" else patch_active(data)
    if was_active != member.active:
        member.access_version += 1
    member.save()
    return HttpResponse(status=204) if method == "DELETE" else reply(resource(member))


def discovery(kind):
    if kind == "ServiceProviderConfig":
        return reply({
            "schemas": [CORE + kind], "patch": {"supported": True},
            "filter": {"supported": True, "maxResults": 100},
            "authenticationSchemes": [{"type": "oauthbearertoken", "name": "Bearer"}],
            **{k: {"supported": False} for k in ("bulk", "sort", "etag", "changePassword")},
        })
    if kind == "ResourceTypes":
        return listing([{"schemas": [CORE + "ResourceType"], "id": "User",
                         "name": "User", "endpoint": "/Users", "schema": USER}], 1)
    attrs = [
        {"name": key, "type": typ, "multiValued": key == "emails", "required": key != "emails"}
        for key, typ in (("userName", "string"), ("active", "boolean"), ("emails", "complex"))
    ]
    attrs[-1]["subAttributes"] = [{"name": "value", "type": "string"},
                                  {"name": "primary", "type": "boolean"}]
    return listing([{"schemas": [CORE + "Schema"], "id": USER, "name": "User",
                     "attributes": attrs}], 1)


@csrf_exempt
@never_cache
def endpoint(request, kind, pk=None):
    token = settings.MEMBER_SCIM_TOKEN
    if not settings.MEMBER_SCIM_ENABLED or not settings.MEMBER_SCIM_ISSUER or len(token) < 32:
        return HttpResponse(status=404)
    if not secrets.compare_digest(request.headers.get("Authorization", "").encode(),
                                  ("Bearer " + token).encode()):
        result = error(401, "Unauthorized")
        result["WWW-Authenticate"] = "Bearer"
        return result
    query = MemberIdentity.objects.filter(issuer=settings.MEMBER_SCIM_ISSUER)
    try:
        if kind != "Users":
            return discovery(kind) if request.method == "GET" else error(405, "Read only")
        if request.method == "GET":
            return reply(resource(query.get(pk=UUID(pk)))) if pk else users(query, request.GET)
        if request.method not in (("PUT", "PATCH", "DELETE") if pk else ("POST",)):
            return error(405, "Unsupported method")
        return sync(request, query, pk)
    except MemberIdentity.DoesNotExist:
        return error(404, "Unknown identity")
    except IntegrityError:
        return error(409, "Identity conflict")
    except (ValueError, KeyError, TypeError, AttributeError, ValidationError, RecursionError, RequestDataTooBig):
        return error(400, "Invalid SCIM request")


urlpatterns = [
    re_path(r"^(?P<kind>Users|Schemas|ResourceTypes|ServiceProviderConfig)/?$", endpoint),
    re_path(r"^(?P<kind>Users)/(?P<pk>[0-9a-fA-F-]{36})/?$", endpoint),
]
