from django import forms


class UnlockRequestForm(forms.Form):
    reason = forms.CharField(
        label="Motivo de la solicitud (opcional)",
        required=False,
        max_length=500,
        widget=forms.Textarea(
            attrs={"rows": 3, "placeholder": "Por ejemplo: olvidé que había cambiado mi contraseña."}
        ),
    )
