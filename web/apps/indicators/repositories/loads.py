# Cargas ejecutadas y los problemas que encontraron, para Proceso e Impacto.

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime

from django.db.models import Count, Min, Q
from django.utils import timezone

from apps.indicators.services.periods import month_of
from apps.uploads.models import Load, LoadError, LoadRow, NoDataPeriod
from apps.uploads.repositories import ErrorFileRepository

FINISHED = (Load.Status.VALID, Load.Status.WITH_ERRORS, Load.Status.NOT_RUN)


@dataclass(frozen=True)
class LoadFact:
    id: int
    plant_id: int
    category_id: int
    file_id: int | None
    start: date | None
    end: date | None
    is_historic: bool
    total: int
    valid: int
    rejected: int
    created_at: datetime
    started_at: datetime | None
    processed_at: datetime | None

    @property
    def day(self) -> date:
        return timezone.localtime(self.created_at).date()

    @property
    def month(self) -> int:
        return month_of(self.day)


class LoadFactRepository:
    def _scoped(self, queryset, scope, prefix=""):
        """Deja solo las plantas y categorías que el usuario puede ver."""
        queryset = queryset.filter(**{f"{prefix}category_id__in": scope.category_ids})
        if scope.plant_ids is None:
            return queryset
        return queryset.filter(**{f"{prefix}plant_id__in": scope.plant_ids})

    def finished(self, scope) -> list[LoadFact]:
        """Cargas que revisaron al menos una fila, de la más antigua a la más nueva."""
        loads = self._scoped(Load.objects.filter(status__in=FINISHED, total_rows__gt=0), scope)
        fields = (
            "id", "plant_id", "category_id", "original_file_id", "period_start", "period_end", "is_historic",
            "total_rows", "valid_rows", "rejected_rows", "created_at", "started_at", "processed_at",
        )  # fmt: skip
        rows = loads.order_by("created_at", "id").values_list(*fields)
        return [LoadFact(*row[:8], row[8] or 0, row[9] or 0, *row[10:]) for row in rows]

    def problems(self, scope, plant_id: int | None, spans: list[tuple[datetime, datetime]]) -> Counter:
        """Errores de las cargas de esas fechas, contados por tipo de regla y motivo."""
        dates = Q()
        for start, end in spans:
            dates |= Q(created_at__gte=start, created_at__lt=end)
        loads = self._scoped(Load.objects.filter(dates, status__in=FINISHED, total_rows__gt=0), scope)
        if plant_id:
            loads = loads.filter(plant_id=plant_id)
        errors = LoadError.objects.filter(
            severity=LoadError.Severity.ERROR, load_id__in=loads.order_by().values("pk")
        )
        groups = errors.order_by().values_list("rule_id", "reason").annotate(total=Count("id"))
        counter = Counter()
        for rule_id, reason, total in groups:
            counter[rule_id, reason] += total
        return counter

    def error_files(self, load_ids: Iterable[int]) -> list[Load]:
        """Archivos con filas por corregir y su seguimiento."""
        wanted = set(load_ids)
        fields = ("id", "corrected", "errors_downloaded_at", "emailed")
        files = ErrorFileRepository().all().filter(rejected_rows__gt=0, is_historic=False)
        return [row for row in files.values(*fields) if row["id"] in wanted]

    def first_arrivals(self, scope) -> list[tuple[int, int, date, datetime]]:
        """Por planta, categoría y día de muestreo, cuándo llegó el primer dato válido."""
        rows = LoadRow.objects.filter(is_valid=True, sampled_on__isnull=False, load__is_historic=False)
        groups = self._scoped(rows, scope, "load__").order_by()
        groups = groups.values_list("load__plant_id", "load__category_id", "sampled_on")
        return list(groups.annotate(first=Min("load__created_at")))

    def historic_days(self, scope, since: date) -> list[tuple[int, int, date]]:
        """Días que ya vinieron en un histórico desde esa fecha."""
        rows = LoadRow.objects.filter(is_valid=True, sampled_on__gte=since, load__is_historic=True)
        groups = self._scoped(rows, scope, "load__").order_by()
        return list(groups.values_list("load__plant_id", "load__category_id", "sampled_on").distinct())

    def declared(self, scope) -> set[tuple[int, int, date]]:
        """Periodos que la planta declaró sin datos."""
        periods = self._scoped(NoDataPeriod.objects.filter(cancelled_at__isnull=True), scope)
        return set(periods.values_list("plant_id", "category_id", "period_start"))
