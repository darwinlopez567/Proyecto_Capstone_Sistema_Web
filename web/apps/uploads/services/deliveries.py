# Estado de la entrega de cada planta y categoría en un periodo. Es la base del monitoreo:
# un periodo declarado sin datos no es una entrega faltante.

from datetime import date
from enum import StrEnum

from apps.uploads.repositories import DeliveryRepository
from core.repositories import CatalogRepository


class DeliveryStatus(StrEnum):
    DELIVERED = "entregado"
    NO_DATA = "sin_datos"
    MISSING = "faltante"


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
                if pair in delivered:
                    result[pair] = DeliveryStatus.DELIVERED
                elif pair in declared:
                    result[pair] = DeliveryStatus.NO_DATA
                else:
                    result[pair] = DeliveryStatus.MISSING
        return result
