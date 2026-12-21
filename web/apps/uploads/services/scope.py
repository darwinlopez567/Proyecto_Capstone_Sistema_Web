# Plantas y categorías que un usuario puede cargar.

from dataclasses import dataclass

from apps.structures.models import StructureVersion
from core.models import Category, Plant
from core.permissions import Role
from core.repositories import CatalogRepository


@dataclass
class UploadScope:
    plants: list[Plant]
    categories: list[Category]
    categories_by_plant: dict[int, list[int]]
    ready_ids: set[int]
    chooses_plant: bool

    def plants_for(self, category: Category, chosen: Plant | None) -> list[Plant]:
        """La planta elegida o, si el usuario tiene plantas asignadas, todas las que entregan la categoría."""
        candidates = [chosen] if self.chooses_plant else self.plants
        return [
            plant
            for plant in candidates
            if plant and category.pk in self.categories_by_plant.get(plant.pk, [])
        ]


def upload_scope(user) -> UploadScope:
    catalogs = CatalogRepository()
    plants = catalogs.active_plants()
    allowed = user.allowed_plant_ids()
    if allowed is not None:
        plants = plants.filter(pk__in=allowed)
    plants = list(plants)

    categories = catalogs.active_categories()
    if user.role == Role.PLANT_USER:
        categories = categories.filter(pk__in=user.categories.values("pk"))
    mapping = catalogs.categories_by_plant()
    delivered = {pk for plant in plants for pk in mapping.get(plant.pk, [])}
    categories = [category for category in categories if category.pk in delivered]
    ready = StructureVersion.objects.filter(is_current=True).values_list("category_id", flat=True)
    return UploadScope(plants, categories, mapping, set(ready), chooses_plant=allowed is None)
