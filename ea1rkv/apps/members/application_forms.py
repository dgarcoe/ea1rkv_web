from django import forms
from django.utils.translation import gettext_lazy as _
from .applications import MembershipApplication


class MembershipApplicationForm(forms.ModelForm):
    website = forms.CharField(required=False, widget=forms.HiddenInput)
    privacy_accepted = forms.BooleanField(label=_("He leído la información de protección de datos."))

    class Meta:
        model = MembershipApplication
        fields = ["full_name", "email", "callsign", "address", "phone", "identity_number", "message",
                  "image_consent", "directory_consent", "privacy_accepted"]
        widgets = {"message": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ("address", "phone", "identity_number"):
            self.fields[name].required = True
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-check-input" if isinstance(field.widget, forms.CheckboxInput) else "form-control"
