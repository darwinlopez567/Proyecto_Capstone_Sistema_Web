# Estado de la entrega de cada planta y categoría en un periodo. Es la base del monitoreo:
# un periodo declarado sin datos no es una entrega faltante.

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from apps.uploads.models import NoDataPeriod
from apps.uploads.repositories import DeliveryRepository
from core.repositories import CatalogRepository


class DeliveryStatus(StrEnum):
    DELIVERED = "entregado"
    NO_DATA = "sin_datos"
    MISSING = "faltante"


@dataclass(frozen=True)
class PeriodDelivery:
    start: date
    end: date
    status: DeliveryStatus
    rows: int = 0
    loaded_at: datetime | None = None
    declaration: NoDataPeriod | None = None


def resolve_status(has_data: bool, is_declared: bool) -> DeliveryStatus:
    if has_data:
        return DeliveryStatus.DELIVERED
    return DeliveryStatus.NO_DATA if is_declared else DeliveryStatus.MISSING


class DeliveryService:
    def __init__(self, deliveries: DeliveryRepository, catalogs: CatalogRepository):
        self.deliveries = deliveries
        self.catalogs = catalogs

    def statuses(
        self, plant_ids: list[int], frequency: str, start: date, end: date
    ) -> dict[tuple[int, int], DeliveryStatus]:
        """Estado por planta y categoría, solo de las que se entregan con esa frecuencia.

        Si después de declarar el periodo sin datos llega una carga, cuenta como entregado.
        """
        delivered = self.deliveries.delivered(plant_ids, start, end)
        declared = self.deliveries.declared(plant_ids, start, end)
        frequencies = self.catalogs.frequencies_by_plant()
        result = {}
        for plant_id in plant_ids:
            for category_id, value in frequencies.get(plant_id, {}).items():
                if value != frequency:
                    continue
                pair = (plant_id, category_id)
                result[pair] = resolve_status(pair in delivered, pair in declared)
        return result

    def with_data(self, plant_ids: list[int], start: date, end: date) -> set[tuple[int, int]]:
        """Plantas y categorías con datos en esas fechas, sin importar su frecuencia."""
        return self.deliveries.delivered(plant_ids, start, end)

    def history(
        self, plant_id: int, category_id: int, periods: list[tuple[date, date]]
    ) -> list[PeriodDelivery]:
        """Estado de una planta y categoría en cada periodo de la lista."""
        limits = min(start for start, _ in periods), max(end for _, end in periods)
        days = self.deliveries.rows_by_day(plant_id, category_id, *limits)
        declared = {
            (item.period_start, item.period_end): item
            for item in self.deliveries.declarations(plant_id, category_id, *limits)
        }
        result = []
        for start, end in periods:
            found = [day for day in days if start <= day["sampled_on"] <= end]
            declaration = declared.get((start, end))
            result.append(
                PeriodDelivery(
                    start,
                    end,
                    resolve_status(bool(found), declaration is not None),
                    rows=sum(day["total"] for day in found),
                    loaded_at=max((day["loaded_at"] for day in found), default=None),
                    declaration=declaration,
                )
            )
        return result
