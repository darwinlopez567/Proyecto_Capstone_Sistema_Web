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
    frequencies_by_plant: dict[int, dict[int, str]]
    ready_ids: set[int]
    all_selected: bool  # el usuario de planta empieza con todas sus plantas marcadas

    @property
    def chooses_plants(self) -> bool:
        return len(self.plants) > 1

    def plants_for(self, category: Category, chosen: list[Plant]) -> list[Plant]:
        """De las plantas elegidas, las que entregan la categoría."""
        return [plant for plant in chosen if category.pk in self.frequencies_by_plant.get(plant.pk, {})]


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
    mapping = catalogs.frequencies_by_plant()
    delivered = {pk for plant in plants for pk in mapping.get(plant.pk, {})}
    categories = [category for category in categories if category.pk in delivered]
    ready = StructureVersion.objects.filter(is_current=True).values_list("category_id", flat=True)
    return UploadScope(plants, categories, mapping, set(ready), all_selected=allowed is not None)
