from django import forms

from apps.rules.models import RuleVersion
from core.forms import StyledFormMixin
from core.models import Category, Plant

REJECTED, RECOVERED = "rechazadas", "recuperadas"


class RuleVersionField(forms.ModelChoiceField):
    def label_from_instance(self, version: RuleVersion) -> str:
        return f"Versión {version.number}{' (vigente)' if version.is_current else ''}"


class ReprocessForm(StyledFormMixin, forms.Form):
    category = forms.ModelChoiceField(
        label="Categoría",
        queryset=Category.objects.none(),
        empty_label="Seleccione una categoría",
        error_messages={"required": "Seleccione la categoría."},
    )
    version = RuleVersionField(
        label="Versión de reglas",
        queryset=RuleVersion.objects.none(),
        empty_label="Seleccione una versión",
        error_messages={"required": "Seleccione la versión de reglas."},
    )

    def __init__(self, *args, options: dict[int, dict], **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(pk__in=options)
        versions = RuleVersion.objects.filter(category_id__in=options, published_at__isnull=False)
        self.fields["version"].queryset = versions.order_by("category_id", "-number")

    def clean(self):
        data = super().clean()
        category, version = data.get("category"), data.get("version")
        if category and version and version.category_id != category.pk:
            self.add_error("version", "Esa versión es de otra categoría.")
        return data


class ChangedRowsForm(StyledFormMixin, forms.Form):
    change = forms.ChoiceField(
        label="Cambio",
        required=False,
        choices=[("", "Todos"), (REJECTED, "Pasan a rechazadas"), (RECOVERED, "Pasan a válidas")],
    )
    plant = forms.ModelChoiceField(
        label="Planta", required=False, queryset=Plant.objects.none(), empty_label="Todas"
    )

    def __init__(self, *args, plant_ids, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["plant"].queryset = Plant.objects.filter(pk__in=plant_ids)

    def criteria(self) -> dict:
        if not self.is_valid():
            return {}
        was_valid = {REJECTED: True, RECOVERED: False}.get(self.cleaned_data["change"])
        return {"was_valid": was_valid, "plant": self.cleaned_data["plant"]}
