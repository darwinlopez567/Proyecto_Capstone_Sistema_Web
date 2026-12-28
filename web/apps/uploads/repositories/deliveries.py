# Qué plantas entregaron datos de cada categoría y cuáles declararon que no tuvieron.

from datetime import date

from apps.uploads.models import LoadRow, NoDataPeriod

Pair = tuple[int, int]  # planta y categoría


class DeliveryRepository:
    def delivered(self, plant_ids: list[int], start: date, end: date) -> set[Pair]:
        """Pares con al menos una fila válida y vigente con fecha de muestreo en el periodo."""
        rows = LoadRow.objects.filter(
            load__plant_id__in=plant_ids,
            load__is_current=True,
            is_current=True,
            is_valid=True,
            sampled_on__range=(start, end),
        )
        return set(rows.values_list("load__plant_id", "load__category_id").distinct())

    def declared(self, plant_ids: list[int], start: date, end: date) -> set[Pair]:
        periods = NoDataPeriod.objects.filter(
            plant_id__in=plant_ids, period_start=start, period_end=end, cancelled_at__isnull=True
        )
        return set(periods.values_list("plant_id", "category_id"))
