# Reprocesos y los datos guardados sobre los que se hacen (HU-22).

from collections.abc import Iterable

from django.db import transaction
from django.db.models import Count, QuerySet, Sum

from apps.history.models import Reprocess, ReprocessLoad, ReprocessRow
from apps.rules.models import RuleVersion
from apps.uploads.models import Load, LoadRow
from core.models import Category, FileRecord, Plant

Status = Reprocess.Status
PROCESSED = (Load.Status.VALID, Load.Status.WITH_ERRORS)
# SQL Server admite 2.100 parámetros por consulta.
MAX_IDS = 2000


class ReprocessRepository:
    def all(self) -> QuerySet[Reprocess]:
        reprocesses = Reprocess.objects.select_related("category", "rule_version", "user")
        return reprocesses.annotate(
            row_total=Sum("loads__rows"),
            recovered_total=Sum("loads__recovered"),
            rejected_total=Sum("loads__rejected"),
        ).order_by("-created_at", "-id")

    def saved_data(self) -> dict[int, dict[str, int]]:
        """Filas, cargas y plantas con datos vigentes de cada categoría."""
        rows = LoadRow.objects.filter(
            is_current=True, load__is_current=True, load__status__in=PROCESSED
        ).values("load__category_id")
        totals = rows.annotate(
            rows=Count("id"),
            loads=Count("load_id", distinct=True),
            plants=Count("load__plant_id", distinct=True),
        ).order_by()
        return {
            item["load__category_id"]: {key: item[key] for key in ("rows", "loads", "plants")}
            for item in totals
        }

    def published_versions(self) -> QuerySet[RuleVersion]:
        versions = RuleVersion.objects.filter(published_at__isnull=False)
        return versions.select_related("category").order_by("category_id", "-number")

    def running(self, category: Category) -> bool:
        return Reprocess.objects.filter(
            category=category, status__in=(Status.PENDING, Status.COMPARING, Status.APPLYING)
        ).exists()

    @transaction.atomic
    def create(self, category: Category, version: RuleVersion, user) -> Reprocess:
        """Una comparación sin decidir de la misma categoría queda descartada."""
        Reprocess.objects.filter(category=category, status=Status.COMPARED).update(status=Status.DISCARDED)
        return Reprocess.objects.create(category=category, rule_version=version, user=user)

    def change_status(self, reprocess: Reprocess, status: str, new: str, message: str | None = None) -> bool:
        """Cambia el estado solo si sigue siendo el esperado."""
        found = Reprocess.objects.filter(pk=reprocess.pk, status=status)
        return bool(found.update(status=new, message=message))

    def loads(self, reprocess: Reprocess) -> list[ReprocessLoad]:
        return list(ReprocessLoad.objects.filter(reprocess=reprocess).select_related("load"))

    def changed_rows(
        self, reprocess: Reprocess, was_valid: bool | None = None, plant: Plant | None = None
    ) -> QuerySet[ReprocessRow]:
        rows = ReprocessRow.objects.filter(reprocess=reprocess).select_related("load")
        if was_valid is not None:
            rows = rows.filter(was_valid=was_valid)
        if plant:
            rows = rows.filter(load__plant_id=plant.pk)
        return rows.order_by("load_id", "number")

    def plant_names(self) -> dict[int, str]:
        return dict(Plant.objects.values_list("pk", "name"))

    def file_names(self, file_ids: Iterable[int]) -> dict[int, str]:
        ids, names = sorted(set(file_ids)), {}
        for start in range(0, len(ids), MAX_IDS):
            files = FileRecord.objects.filter(pk__in=ids[start : start + MAX_IDS])
            names.update(files.values_list("pk", "name"))
        return names

    def version_numbers(self, ids: Iterable[int]) -> dict[int, int]:
        return dict(RuleVersion.objects.filter(pk__in=set(ids)).values_list("pk", "number"))
