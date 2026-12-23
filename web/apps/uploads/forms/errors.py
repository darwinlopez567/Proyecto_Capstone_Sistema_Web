# Filtros de los archivos con errores y de su vista previa (HU-18).

from django import forms

from apps.uploads.models import LoadError
from apps.uploads.repositories import CORRECTED, DOWNLOADED, EMAILED, PENDING
from core.forms import StyledFormMixin
from core.models import Category, Plant
from core.permissions import Role


class ErrorFileFilterForm(StyledFormMixin, forms.Form):
    text = forms.CharField(label="Archivo", required=False)
    plant = forms.ModelChoiceField(
        label="Planta", queryset=Plant.objects.none(), required=False, empty_label="Todas"
    )
    category = forms.ModelChoiceField(
        label="Categoría", queryset=Category.objects.none(), required=False, empty_label="Todas"
    )
    follow_up = forms.ChoiceField(
        label="Seguimiento",
        choices=[
            ("", "Todos"),
            (PENDING, "Sin descargar"),
            (DOWNLOADED, "Descargado"),
            (EMAILED, "Enviado por correo"),
            (CORRECTED, "Corregido y recargado"),
        ],
        required=False,
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["text"].widget.attrs["placeholder"] = "Nombre del archivo"
        allowed = user.allowed_plant_ids()
        plants = Plant.objects.all() if allowed is None else Plant.objects.filter(pk__in=allowed)
        categories = user.categories.all() if user.role == Role.PLANT_USER else Category.objects.all()
        self.fields["plant"].queryset = plants
        self.fields["category"].queryset = categories

    def criteria(self) -> dict:
        return self.cleaned_data if self.is_valid() else {}


class ErrorFilterForm(StyledFormMixin, forms.Form):
    severity = forms.ChoiceField(
        label="Tipo", choices=[("", "Todos"), *LoadError.Severity.choices], required=False
    )
    column = forms.ChoiceField(label="Columna", required=False)

    def __init__(self, *args, columns: list[str], **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["column"].choices = [("", "Todas"), *((name, name) for name in columns)]

    def criteria(self) -> dict:
        return self.cleaned_data if self.is_valid() else {}
