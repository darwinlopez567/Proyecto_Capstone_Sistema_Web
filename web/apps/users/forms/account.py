from django import forms

from apps.users.repositories import UserRepository
from core.forms import StyledFormMixin
from core.permissions import Role


class AccountForm(StyledFormMixin, forms.Form):
    first_name = forms.CharField(label="Nombres", max_length=80)
    last_name = forms.CharField(label="Apellidos", max_length=80)
    email = forms.EmailField(label="Correo (usuario de acceso)", max_length=254)
    role = forms.ChoiceField(label="Rol", choices=Role.choices, initial=Role.PLANT_USER)

    def __init__(self, *args, user_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user_id = user_id
        self.fields["email"].widget.attrs["autocomplete"] = "off"

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if UserRepository().email_exists(email, exclude_id=self.user_id):
            raise forms.ValidationError("Ya existe un usuario con este correo.")
        return email
