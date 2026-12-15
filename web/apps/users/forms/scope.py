from django import forms

from apps.users.services import PLANT_SCOPED_ROLES
from core.forms import StyledFormMixin
from core.permissions import Role
from core.repositories import CatalogRepository


class ScopeForm(StyledFormMixin, forms.Form):
    plant = forms.ModelChoiceField(label="Planta", queryset=None, required=False, empty_label="Seleccione…")
    categories = forms.ModelMultipleChoiceField(
        label="Categorías que puede cargar",
        queryset=None,
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, role: str, **kwargs):
        super().__init__(*args, **kwargs)
        catalogs = CatalogRepository()
        self.role = role
        self.fields["plant"].queryset = catalogs.active_plants()
        self.fields["categories"].queryset = catalogs.active_categories()
        self.plant_categories = catalogs.categories_by_plant()

    @property
    def needs_plant(self) -> bool:
        return self.role in PLANT_SCOPED_ROLES

    def clean(self):
        data = super().clean()
        if not self.needs_plant:
            return {"plant": None, "categories": []}
        plant, categories = data.get("plant"), data.get("categories") or []
        if plant is None:
            self.add_error("plant", "Seleccione la planta del usuario.")
            return data
        allowed = set(self.plant_categories.get(plant.pk, []))
        if any(category.pk not in allowed for category in categories):
            self.add_error("categories", "Hay categorías que no pertenecen a la planta seleccionada.")
        if self.role == Role.PLANT_USER and not categories:
            self.add_error("categories", "Seleccione al menos una categoría.")
        return data
