from django import forms
from django.core.validators import RegexValidator


class ResetRequestForm(forms.Form):
    email = forms.EmailField(
        label="Correo electrónico",
        max_length=254,
        error_messages={"required": "Ingrese su correo.", "invalid": "Ingrese un correo válido."},
        widget=forms.EmailInput(
            attrs={"autocomplete": "username", "autofocus": True, "placeholder": "nombre@pronaca.com"}
        ),
    )


class ResetCodeForm(forms.Form):
    code = forms.CharField(
        label="Código de verificación",
        max_length=6,
        min_length=6,
        validators=[RegexValidator(r"^\d{6}$", "El código tiene 6 números.")],
        error_messages={
            "required": "Ingrese el código de 6 números.",
            "min_length": "El código tiene 6 números.",
        },
    )
