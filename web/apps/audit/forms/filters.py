from django import forms
from django.contrib.auth import get_user_model

from apps.audit.catalog import action_label
from core.forms import StyledFormMixin
from core.modules import Module


class AuditFilterForm(StyledFormMixin, forms.Form):
    user = forms.ModelChoiceField(
        label="Usuario",
        queryset=get_user_model().objects.order_by("email"),
        required=False,
        empty_label="Todos",
    )
    module = forms.ChoiceField(label="Módulo", required=False)
    action = forms.ChoiceField(label="Acción", required=False)
    date_from = forms.DateField(label="Desde", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(label="Hasta", required=False, widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, actions=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["module"].choices = [("", "Todos"), *Module.choices]
        self.fields["action"].choices = [("", "Todas"), *[(a, action_label(a)) for a in actions]]

    def clean(self):
        data = super().clean()
        start, end = data.get("date_from"), data.get("date_to")
        if start and end and start > end:
            self.add_error("date_to", "La fecha final no puede ser anterior a la inicial.")
        return data

    def criteria(self) -> dict:
        if not self.is_valid():
            return {}
        data = self.cleaned_data
        return {
            "user_id": data["user"].pk if data["user"] else None,
            "module": data["module"],
            "action": data["action"],
            "date_from": data["date_from"],
            "date_to": data["date_to"],
        }
