# Consultas a los catálogos de plantas y categorías.

from core.models import Category, Plant, PlantCategory


class CatalogRepository:
    def active_plants(self):
        return Plant.objects.filter(is_active=True)

    def active_categories(self):
        return Category.objects.filter(is_active=True)

    def plant_names(self) -> dict[int, str]:
        return dict(Plant.objects.values_list("id", "name"))

    def categories_by_plant(self) -> dict[int, list[int]]:
        mapping: dict[int, list[int]] = {}
        for plant_id, category_id in PlantCategory.objects.values_list("plant_id", "category_id"):
            mapping.setdefault(plant_id, []).append(category_id)
        return mapping

    def frequencies_by_plant(self) -> dict[int, dict[int, str]]:
        """Frecuencia con la que cada planta entrega cada categoría. Si no la entrega, no aparece."""
        mapping: dict[int, dict[int, str]] = {}
        rows = PlantCategory.objects.values_list("plant_id", "category_id", "category__frequency")
        for plant_id, category_id, frequency in rows:
            mapping.setdefault(plant_id, {})[category_id] = frequency
        return mapping
