# Calendario de entregas de cada categoría: la regla general y las plantas que la entregan.

from dataclasses import dataclass

from django.db import transaction

from core.delivery_rules import DeliveryRule
from core.models import Category, PlantCategory


@dataclass(frozen=True)
class Schedule:
    general: DeliveryRule
    # Regla propia de cada planta, o None si sigue la general. Si no aplica, la planta no aparece.
    plants: dict[int, DeliveryRule | None]

    @property
    def exceptions(self) -> dict[int, DeliveryRule]:
        return {plant_id: rule for plant_id, rule in self.plants.items() if rule}

    def describe(self, plant_names: dict[int, str]) -> dict[str, str]:
        """Texto para la bitácora."""
        text = {"Regla general": self.general.text}
        for plant_id, name in plant_names.items():
            if plant_id not in self.plants:
                text[name] = "No aplica"
            else:
                rule = self.plants[plant_id]
                text[name] = rule.text if rule else "Regla general"
        return text


class ScheduleRepository:
    def categories(self):
        return Category.objects.filter(is_active=True)

    def all(self) -> dict[int, Schedule]:
        schedules = {item.pk: Schedule(item.delivery_rule, {}) for item in Category.objects.all()}
        for item in PlantCategory.objects.order_by("plant_id"):
            rule = DeliveryRule.of(item) if item.frequency else None
            schedules[item.category_id].plants[item.plant_id] = rule
        return schedules

    def get(self, category_id: int) -> Schedule | None:
        return self.all().get(category_id)

    @transaction.atomic
    def save(self, category_id: int, schedule: Schedule) -> None:
        Category.objects.filter(pk=category_id).update(**schedule.general.fields())
        PlantCategory.objects.filter(category_id=category_id).delete()
        PlantCategory.objects.bulk_create(
            PlantCategory(plant_id=plant_id, category_id=category_id, **(rule.fields() if rule else {}))
            for plant_id, rule in schedule.plants.items()
        )
