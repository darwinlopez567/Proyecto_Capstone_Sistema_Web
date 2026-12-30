# Datos ya cargados en las fechas de una carga pendiente: se avisa antes de reemplazarlos (HU-25).

from dataclasses import dataclass
from datetime import date, datetime

from django.contrib.auth import get_user_model

from apps.uploads.models import Load
from apps.uploads.repositories import LoadRepository
from core.models import Plant


@dataclass
class Overlap:
    """Lo que una carga anterior ya guardó en las fechas elegidas para una planta."""

    load_id: int
    plant: str
    user_id: int
    user: str
    loaded_at: datetime
    first_day: date
    last_day: date
    days: int = 0
    rows: int = 0


class OverlapService:
    def __init__(self, loads: LoadRepository):
        self.loads = loads

    def find(self, loads: list[Load], limits: tuple[date | None, date | None] = (None, None)):
        """Datos vigentes que las cargas reemplazarían, uno por cada carga anterior.

        Un histórico no tiene fechas propias: usa los límites, que son las fechas de su Excel.
        """
        ranges: dict[int, list[tuple]] = {}
        for load in loads:
            limit = limits if load.is_historic else (load.period_start, load.period_end)
            ranges.setdefault(load.plant_id, []).append(limit)
        if not ranges:
            return []
        found: dict[int, Overlap] = {}
        plants = dict(Plant.objects.values_list("pk", "name"))
        for item in self.loads.current_days(list(ranges), loads[0].category_id):
            day, plant_id = item["sampled_on"], item["load__plant_id"]
            if not any(
                (not start or day >= start) and (not end or day <= end) for start, end in ranges[plant_id]
            ):
                continue
            overlap = found.setdefault(
                item["load_id"],
                Overlap(
                    item["load_id"],
                    plants[plant_id],
                    item["load__user_id"],
                    "",
                    item["load__created_at"],
                    day,
                    day,
                ),
            )
            overlap.first_day, overlap.last_day = min(overlap.first_day, day), max(overlap.last_day, day)
            overlap.days += 1
            overlap.rows += item["total"]
        users = get_user_model().objects.in_bulk({overlap.user_id for overlap in found.values()})
        for overlap in found.values():
            overlap.user = users[overlap.user_id].full_name if overlap.user_id in users else "—"
        return sorted(found.values(), key=lambda overlap: (overlap.plant, overlap.first_day))

    def appeared(self, loads: list[Load], reviewed: str) -> list[Overlap]:
        """Datos que se cargaron después de que el usuario revisó el aviso."""
        seen = set(reviewed.split(","))
        return [overlap for overlap in self.find(loads) if str(overlap.load_id) not in seen]
