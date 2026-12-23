# Límites de una carga: el administrador no tiene tope de históricos ni de meses.

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta

from apps.uploads.repositories import LoadRepository
from core.parameters import get_int_parameter
from core.permissions import Role


def last_allowed_day(start: date, months: int) -> date:
    """Último día de un rango de esa cantidad de meses: del 1 de enero, 4 meses llegan al 30 de abril."""
    month = start.month - 1 + months
    year, month = start.year + month // 12, month % 12 + 1
    if start.day > calendar.monthrange(year, month)[1]:
        return date(year, month, calendar.monthrange(year, month)[1])
    return date(year, month, start.day) - timedelta(days=1)


@dataclass(frozen=True)
class UploadLimits:
    max_ranges: int
    max_months: int | None = None
    max_historic: int | None = None
    historic_used: dict[tuple[int, int], int] = field(default_factory=dict)

    def historic_left(self, plant_id: int, category_id: int) -> int | None:
        """Históricos que le quedan a la planta en la categoría; None significa sin límite."""
        if self.max_historic is None:
            return None
        return max(self.max_historic - self.historic_used.get((plant_id, category_id), 0), 0)


def upload_limits(user, plant_ids: list[int]) -> UploadLimits:
    max_ranges = max(get_int_parameter("rangos_max_carga", 3), 1)
    if user.role == Role.ADMIN:
        return UploadLimits(max_ranges)
    return UploadLimits(
        max_ranges,
        max_months=get_int_parameter("meses_max_rango_planta", 4),
        max_historic=get_int_parameter("historicos_max_planta", 2),
        historic_used=LoadRepository().historic_counts(plant_ids),
    )
