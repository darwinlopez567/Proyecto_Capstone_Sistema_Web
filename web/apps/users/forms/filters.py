from django import forms

from core.forms import StyledFormMixin
from core.permissions import Role

STATUS_CHOICES = [
    ("", "Todos"),
    ("activo", "Activo"),
    ("pendiente", "Primer ingreso pendiente"),
    ("bloqueado", "Bloqueado"),
    ("inactivo", "Inactivo"),
]


class UserFilterForm(StyledFormMixin, forms.Form):
    text = forms.CharField(label="Buscar", required=False)
    role = forms.ChoiceField(label="Rol", choices=[("", "Todos"), *Role.choices], required=False)
    status = forms.ChoiceField(label="Estado", choices=STATUS_CHOICES, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["text"].widget.attrs["placeholder"] = "Nombre o correo"

    def criteria(self) -> dict:
        return self.cleaned_data if self.is_valid() else {}
