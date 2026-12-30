from django import forms

from core.forms import StyledFormMixin
from core.models import Category


class CombinedForm(StyledFormMixin, forms.Form):
    category = forms.ModelChoiceField(
        label="Categoría",
        queryset=Category.objects.all(),
        empty_label="Seleccione una categoría",
        error_messages={"required": "Seleccione la categoría."},
    )
    start = forms.DateField(
        label="Muestras desde (opcional)",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    end = forms.DateField(
        label="Hasta (opcional)",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    def clean(self):
        data = super().clean()
        start, end = data.get("start"), data.get("end")
        if start and end and start > end:
            self.add_error("end", "La fecha final no puede ser anterior a la inicial.")
        return data
