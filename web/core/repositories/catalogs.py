# Consultas a los catálogos de plantas y categorías.

from core.delivery_rules import DeliveryRule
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

    def delivery_rules(self) -> dict[int, dict[int, DeliveryRule]]:
        """Regla de entrega de cada planta y categoría: su excepción o la regla general.

        Si la categoría no aplica a la planta, no aparece.
        """
        general = {category.pk: category.delivery_rule for category in Category.objects.all()}
        mapping: dict[int, dict[int, DeliveryRule]] = {}
        for item in PlantCategory.objects.all():
            rule = DeliveryRule.of(item) if item.frequency else general[item.category_id]
            mapping.setdefault(item.plant_id, {})[item.category_id] = rule
        return mapping

    def frequencies_by_plant(self) -> dict[int, dict[int, str]]:
        """Frecuencia con la que cada planta entrega cada categoría. Si no la entrega, no aparece."""
        return {
            plant_id: {category_id: rule.frequency for category_id, rule in rules.items()}
            for plant_id, rules in self.delivery_rules().items()
        }

    def set_plant_categories(self, plant: Plant, category_ids: list[int]) -> None:
        """Cambia las categorías que entrega la planta sin perder las excepciones de las que siguen."""
        current = PlantCategory.objects.filter(plant=plant)
        current.exclude(category_id__in=category_ids).delete()
        existing = set(current.values_list("category_id", flat=True))
        PlantCategory.objects.bulk_create(
            PlantCategory(plant=plant, category_id=pk) for pk in category_ids if pk not in existing
        )
