from django import forms

from apps.structures.repositories import CatalogAdminRepository
from core.forms import StyledFormMixin
from core.models import Category


class CatalogItemForm(StyledFormMixin, forms.Form):
    name = forms.CharField(label="Nombre", max_length=100)

    def __init__(self, *args, catalog, item=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.catalog = catalog
        self.item = item

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        exclude = self.item.pk if self.item else None
        if CatalogAdminRepository().name_exists(self.catalog.model, name, exclude):
            raise forms.ValidationError(
                f"Ya existe {self.catalog.indefinite} {self.catalog.singular} con este nombre."
            )
        return name

    def values(self) -> dict:
        return {"name": self.cleaned_data["name"]}


class PlantForm(CatalogItemForm):
    categories = forms.ModelMultipleChoiceField(
        label="Categorías que entrega",
        queryset=Category.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="Define qué entregas se esperan de la planta en el monitoreo.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["categories"].queryset = CatalogAdminRepository().categories_for_plant_form(self.item)

    def values(self) -> dict:
        return super().values() | {"categories": list(self.cleaned_data["categories"])}


class CategoryForm(CatalogItemForm):
    kind = forms.ChoiceField(label="Tipo", choices=Category.Kind.choices)
    frequency = forms.ChoiceField(label="Frecuencia de entrega", choices=Category.Frequency.choices)
    deadline_day = forms.TypedChoiceField(
        label="Día límite de entrega",
        choices=[("", "Sin día fijo"), *Category.Weekday.choices],
        coerce=int,
        empty_value=None,
        required=False,
    )

    def clean(self):
        data = super().clean()
        if data.get("frequency") == Category.Frequency.WEEKLY and not data.get("deadline_day"):
            self.add_error("deadline_day", "Las categorías semanales necesitan un día límite de entrega.")
        if data.get("frequency") != Category.Frequency.WEEKLY:
            data["deadline_day"] = None
        return data

    def values(self) -> dict:
        data = self.cleaned_data
        return super().values() | {
            "kind": data["kind"],
            "frequency": data["frequency"],
            "deadline_day": data["deadline_day"],
        }


class CatalogFilterForm(StyledFormMixin, forms.Form):
    text = forms.CharField(label="Buscar", required=False)
    status = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todos"), ("activos", "Activos"), ("inactivos", "Inactivos")],
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["text"].widget.attrs["placeholder"] = "Nombre"

    def criteria(self) -> dict:
        if not self.is_valid():
            return {}
        return {"text": self.cleaned_data["text"].strip(), "status": self.cleaned_data["status"]}


FORMS = {"plantas": PlantForm, "categorias": CategoryForm}


def form_class(catalog):
    return FORMS.get(catalog.slug, CatalogItemForm)
