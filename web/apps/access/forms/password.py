from django import forms
from django.contrib.auth.password_validation import validate_password


def password_field(label, autocomplete="new-password"):
    return forms.CharField(
        label=label,
        strip=False,
        error_messages={"required": "Este campo es obligatorio."},
        widget=forms.PasswordInput(attrs={"autocomplete": autocomplete}),
    )


class SetPasswordForm(forms.Form):
    new_password = password_field("Nueva contraseña")
    confirm_password = password_field("Confirmar contraseña")

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_new_password(self):
        password = self.cleaned_data["new_password"]
        validate_password(password, self.user)
        return password

    def clean(self):
        data = super().clean()
        if data.get("new_password") and data.get("confirm_password") != data["new_password"]:
            self.add_error("confirm_password", "Las contraseñas no coinciden.")
        return data


class ChangePasswordForm(SetPasswordForm):
    current_password = password_field("Contraseña actual", "current-password")
    field_order = ["current_password", "new_password", "confirm_password"]

    def clean_current_password(self):
        password = self.cleaned_data["current_password"]
        if not self.user.check_password(password):
            raise forms.ValidationError("La contraseña actual no es correcta.")
        return password
