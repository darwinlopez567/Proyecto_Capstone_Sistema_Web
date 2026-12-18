from django import forms

from apps.users.services import PLANT_SCOPED_ROLES
from core.forms import StyledFormMixin
from core.permissions import Role
from core.repositories import CatalogRepository


class ScopeForm(StyledFormMixin, forms.Form):
    plants = forms.ModelMultipleChoiceField(
        label="Plantas",
        queryset=None,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="Marque varias si el usuario llena un solo Excel para más de una planta.",
    )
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
        self.fields["plants"].queryset = catalogs.active_plants()
        self.fields["categories"].queryset = catalogs.active_categories()
        self.plant_categories = catalogs.categories_by_plant()

    @property
    def needs_plant(self) -> bool:
        return self.role in PLANT_SCOPED_ROLES

    def clean(self):
        data = super().clean()
        if not self.needs_plant:
            return {"plants": [], "categories": []}
        plants, categories = data.get("plants") or [], data.get("categories") or []
        if not plants:
            self.add_error("plants", "Seleccione al menos una planta.")
            return data
        allowed = {pk for plant in plants for pk in self.plant_categories.get(plant.pk, [])}
        if any(category.pk not in allowed for category in categories):
            self.add_error(
                "categories", "Hay categorías que no entrega ninguna de las plantas seleccionadas."
            )
        if self.role == Role.PLANT_USER and not categories:
            self.add_error("categories", "Seleccione al menos una categoría.")
        return data
