from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Max

from apps.uploads.models import Load, LoadRow
from core.models import FileRecord
from core.permissions import Role

# Un histórico pendiente ocupa un intento y lo libera al descartarse. No cuentan
# los que fallaron ni los que no pasaron la verificación.
COUNTED = (Load.Status.PENDING, Load.Status.PROCESSING, Load.Status.VALID, Load.Status.WITH_ERRORS)


class LoadRepository:
    @transaction.atomic
    def create_pending(self, plant_ids: list[int], ranges: list[tuple], **fields) -> list[Load]:
        """Una carga por planta y rango para el mismo archivo; no es vigente hasta que se procese."""
        return [
            Load.objects.create(
                plant_id=plant_id,
                period_start=start,
                period_end=end,
                status=Load.Status.PENDING,
                is_current=False,
                **fields,
            )
            for plant_id in plant_ids
            for start, end in ranges
        ]

    def historic_counts(self, plant_ids: list[int]) -> dict[tuple[int, int], int]:
        """Históricos usados por planta y categoría, sin contar los que cargó un administrador."""
        admins = get_user_model().objects.filter(role=Role.ADMIN).values("pk")
        rows = (
            Load.objects.filter(is_historic=True, plant_id__in=plant_ids, status__in=COUNTED)
            .exclude(user_id__in=admins)
            .values("plant_id", "category_id")
            .annotate(total=Count("id"))
            .order_by()
        )
        return {(row["plant_id"], row["category_id"]): row["total"] for row in rows}

    def pending(self, user_id: int):
        return Load.objects.filter(
            user_id=user_id, status=Load.Status.PENDING, original_file_id__isnull=False
        ).order_by("-created_at", "id")

    def pending_by_file(self, user_id: int, file_id: int) -> list[Load]:
        return list(self.pending(user_id).filter(original_file_id=file_id))

    def executed(self, user_id: int, file_ids: list[int]) -> list[Load]:
        """Cargas de esos archivos que ya se mandaron a ejecutar."""
        loads = Load.objects.filter(user_id=user_id, original_file_id__in=file_ids)
        return list(loads.exclude(status=Load.Status.PENDING).order_by("-original_file_id", "id"))

    def recent_executed_files(self, user_id: int, limit: int) -> list[int]:
        loads = Load.objects.filter(user_id=user_id, original_file_id__isnull=False)
        groups = loads.exclude(status=Load.Status.PENDING).order_by().values("original_file_id")
        latest = groups.annotate(last=Max("id")).order_by("-last")[:limit]
        return [row["original_file_id"] for row in latest]

    def current_days(self, plant_ids: list[int], category_id: int) -> list[dict]:
        """Filas válidas y vigentes por carga y fecha de muestreo."""
        rows = LoadRow.objects.filter(
            load__plant_id__in=plant_ids,
            load__category_id=category_id,
            load__is_current=True,
            is_current=True,
            is_valid=True,
            sampled_on__isnull=False,
        )
        fields = ("load_id", "load__plant_id", "load__user_id", "load__created_at", "sampled_on")
        return list(rows.values(*fields).annotate(total=Count("id")).order_by())

    def files(self, file_ids: set[int]) -> dict[int, FileRecord]:
        """Datos de los archivos sin traer su contenido."""
        return FileRecord.objects.defer("content").in_bulk(file_ids)

    def delete(self, loads: list[Load]) -> None:
        Load.objects.filter(pk__in=[load.pk for load in loads]).delete()
