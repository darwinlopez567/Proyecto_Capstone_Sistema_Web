from django import forms

from core.forms import StyledFormMixin
from core.models import Category, Plant
from core.permissions import Role

VALIDITY_CHOICES = [
    ("", "Todos"),
    ("vigente", "Vigente"),
    ("reemplazada", "Reemplazada"),
    ("en_espera", "En espera"),
    ("sin_efecto", "Sin efecto"),
]


class HistoryFilterForm(StyledFormMixin, forms.Form):
    text = forms.CharField(label="Archivo", required=False)
    plant = forms.ModelChoiceField(
        label="Planta", queryset=Plant.objects.none(), required=False, empty_label="Todas"
    )
    category = forms.ModelChoiceField(
        label="Categoría", queryset=Category.objects.none(), required=False, empty_label="Todas"
    )
    validity = forms.ChoiceField(label="Estado", choices=VALIDITY_CHOICES, required=False)
    date_from = forms.DateField(
        label="Subido desde", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    date_to = forms.DateField(label="Hasta", required=False, widget=forms.DateInput(attrs={"type": "date"}))

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["text"].widget.attrs["placeholder"] = "Nombre del archivo"
        allowed = user.allowed_plant_ids()
        plants = Plant.objects.all() if allowed is None else Plant.objects.filter(pk__in=allowed)
        categories = user.categories.all() if user.role == Role.PLANT_USER else Category.objects.all()
        self.fields["plant"].queryset = plants
        self.fields["category"].queryset = categories

    def clean(self):
        data = super().clean()
        start, end = data.get("date_from"), data.get("date_to")
        if start and end and start > end:
            self.add_error("date_to", "La fecha final no puede ser anterior a la inicial.")
        return data

    def criteria(self) -> dict:
        return self.cleaned_data if self.is_valid() else {}
