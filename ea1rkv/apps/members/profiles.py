from django import forms
from django.conf import settings
from django.db import transaction
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone

from .models import ClubProfile, MemberIdentity, PortalEvent, ProfileChange


class Contact(forms.ModelForm):
    locator = forms.RegexField(r"(?i)^[a-r]{2}[0-9]{2}(?:[a-x]{2}(?:[0-9]{2})?)?$",
                               required=False, max_length=8)

    def clean_locator(self):
        return self.cleaned_data["locator"].upper()

    class Meta:
        model = ClubProfile
        fields = ["phone", "address", "locator"]


class Permissions(forms.ModelForm):
    class Meta:
        model = ClubProfile
        fields = ["image_consent", "directory_consent"]


class Personal(forms.ModelForm):
    class Meta:
        model = ClubProfile
        fields = ["name", "callsign", "identity_number", "birth_date"]
        widgets = {"birth_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}

    def clean_birth_date(self):
        date = self.cleaned_data["birth_date"]
        if date and date > timezone.localdate():
            raise forms.ValidationError(self.labels["conflict"])
        return date


def log(actor, profile, action, details=None):
    PortalEvent.objects.create(actor=actor, subject=profile, action=action, details=details or {})


def status(profile, labels):
    if profile.departed:
        return labels["left"]
    if not profile.enabled:
        return labels["suspended"]
    return labels["active"] if profile.identity.active else labels["inactive"]


@transaction.atomic
def record(request, actor, ctx, management):
    if management and not ctx["board"]:
        return HttpResponseForbidden()
    query = ClubProfile.objects.filter(identity__issuer=settings.MEMBER_SCIM_ISSUER)
    post = request.method == "POST"
    if post:
        query = query.select_for_update()
    if management:
        key = request.GET.get("id", "")
        if not key.isdecimal() or len(key) > 18:
            raise Http404
        profile = get_object_or_404(query, pk=int(key))
    else:
        profile = get_object_or_404(query, identity=actor)
    text = ctx["t"]
    data = request.POST
    action = data.get("operation", "contact") if post else ""
    target = request.path + ("?id=" + str(profile.pk) + "&" if management else "?") + "ok=1"
    protected = profile.identity.uid in settings.CLUB_BOARD_UIDS
    pending = ProfileChange.objects.filter(profile=profile).first()
    if action in ("leave", "return"):
        if not management or protected or data.get("confirm") != str(profile.number):
            return HttpResponseForbidden()
        if bool(profile.departed) != (action == "return"):
            return HttpResponseForbidden()
        identity = MemberIdentity.objects.select_for_update().get(pk=profile.identity_id)
        identity.access_version += 1
        identity.save(update_fields=["access_version"])
        profile.enabled = action == "return"
        profile.departed = None if profile.enabled else timezone.localdate()
        if not profile.enabled:
            profile.image_consent = profile.directory_consent = False
            if pending:
                pending.delete()
        profile.save()
        log(actor, profile, action)
        return redirect(target)
    if action and profile.departed:
        return HttpResponseForbidden()
    if action in ("approve", "reject", "cancel"):
        if (not pending or data.get("revision") != pending.requested.isoformat()
                or management != (action != "cancel") or (management and profile.identity_id == actor.pk)):
            return HttpResponseForbidden()
        if action == "approve":
            for key, value in pending.changes.items():
                setattr(profile, key, value)
            profile.save(update_fields=list(pending.changes))
        log(actor, profile, action, {"fields": list(pending.changes)})
        pending.delete()
        return redirect(target)

    forms_to_show = {"contact": Contact, "personal": Personal}
    if not management:
        forms_to_show["permissions"] = Permissions
    elif pending or profile.identity_id == actor.pk:
        forms_to_show.pop("personal")
    if post and action not in forms_to_show:
        return HttpResponseForbidden()
    for key, cls in forms_to_show.items():
        form = cls(data if key == action else None, instance=profile)
        form.labels = text
        for field_name, field in form.fields.items():
            field.label = text[field_name]
            if key != "permissions":
                field.widget.attrs["class"] = "form-control"
        ctx[key] = form
        if key == action and form.is_valid():
            if not form.has_changed():
                return redirect(target)
            changes = {name: form.cleaned_data[name] for name in form.changed_data}
            if key == "personal" and not management:
                if pending:
                    return HttpResponseForbidden()
                if changes.get("birth_date"):
                    changes["birth_date"] = changes["birth_date"].isoformat()
                ProfileChange.objects.create(profile=profile, changes=changes)
                log(actor, profile, "requested", {"fields": list(changes)})
            else:
                profile.save(update_fields=form.changed_data)
                log(actor, profile, key, changes if key == "permissions" else {"fields": list(changes)})
            return redirect(target)
    history = profile.portalevent_set.exclude(action="download").select_related("actor").order_by("-pk")[:30]
    for event in history:
        event.label = text.get("approved" if event.action == "approve" else event.action, event.action)
        event.fields = [text.get(k, k) for k in event.details.get("fields", [])]
        for name in Permissions.Meta.fields:
            if name in event.details:
                event.fields.append(text[name] + ": " + text["yes" if event.details[name] else "no"])
    ctx.update(record=profile, managing=management, protected=protected, history=history,
               status=status(profile, text), pending=pending,
               changes=[(text[k], getattr(profile, k), v) for k, v in pending.changes.items()] if pending else [])
