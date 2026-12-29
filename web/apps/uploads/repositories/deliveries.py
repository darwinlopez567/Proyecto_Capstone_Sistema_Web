# Qué plantas entregaron datos de cada categoría y cuáles declararon que no tuvieron.

from datetime import date

from django.db.models import Count, Max

from apps.uploads.models import LoadRow, NoDataPeriod

Pair = tuple[int, int]  # planta y categoría


class DeliveryRepository:
    def _valid_rows(self, start: date, end: date):
        return LoadRow.objects.filter(
            load__is_current=True, is_current=True, is_valid=True, sampled_on__range=(start, end)
        )

    def delivered(self, plant_ids: list[int], start: date, end: date) -> set[Pair]:
        """Pares con al menos una fila válida y vigente con fecha de muestreo en el periodo."""
        rows = self._valid_rows(start, end).filter(load__plant_id__in=plant_ids)
        return set(rows.values_list("load__plant_id", "load__category_id").distinct())

    def declared(self, plant_ids: list[int], start: date, end: date) -> set[Pair]:
        periods = NoDataPeriod.objects.filter(
            plant_id__in=plant_ids, period_start=start, period_end=end, cancelled_at__isnull=True
        )
        return set(periods.values_list("plant_id", "category_id"))

    def rows_by_day(self, plant_id: int, category_id: int, start: date, end: date) -> list[dict]:
        """Filas válidas y última carga de cada fecha de muestreo."""
        rows = self._valid_rows(start, end).filter(load__plant_id=plant_id, load__category_id=category_id)
        return list(
            rows.values("sampled_on")
            .annotate(total=Count("id"), loaded_at=Max("load__created_at"))
            .order_by()
        )

    def declarations(self, plant_id: int, category_id: int, start: date, end: date) -> list[NoDataPeriod]:
        """Periodos declarados sin datos que siguen vigentes."""
        periods = NoDataPeriod.objects.filter(
            plant_id=plant_id,
            category_id=category_id,
            period_start__gte=start,
            period_end__lte=end,
            cancelled_at__isnull=True,
        )
        return list(periods.select_related("user"))
