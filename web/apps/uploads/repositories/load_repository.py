from django.db import transaction

from apps.uploads.models import Load
from core.models import FileRecord


class LoadRepository:
    @transaction.atomic
    def create_pending(self, plant_ids: list[int], **fields) -> list[Load]:
        """Una carga por planta para el mismo archivo; no es vigente hasta que se procese."""
        return [
            Load.objects.create(plant_id=plant_id, status=Load.Status.PENDING, is_current=False, **fields)
            for plant_id in plant_ids
        ]

    def pending(self, user_id: int):
        return Load.objects.filter(
            user_id=user_id, status=Load.Status.PENDING, original_file_id__isnull=False
        ).order_by("-created_at", "id")

    def pending_by_file(self, user_id: int, file_id: int) -> list[Load]:
        return list(self.pending(user_id).filter(original_file_id=file_id))

    def files(self, file_ids: set[int]) -> dict[int, FileRecord]:
        """Datos de los archivos sin traer su contenido."""
        return FileRecord.objects.defer("content").in_bulk(file_ids)

    def delete(self, loads: list[Load]) -> None:
        Load.objects.filter(pk__in=[load.pk for load in loads]).delete()
