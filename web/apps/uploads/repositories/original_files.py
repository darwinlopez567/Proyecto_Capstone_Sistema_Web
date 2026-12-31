# Excel originales que siguen guardados y las cargas que los usan.

from django.db.models import Count, Sum

from apps.uploads.models import Load
from core.models import FileRecord


class OriginalFileRepository:
    def _stored(self):
        originals = Load.objects.filter(original_file_id__isnull=False).values("original_file_id")
        return FileRecord.objects.filter(pk__in=originals, removed_at__isnull=True)

    def loads(self) -> list[Load]:
        """Cargas cuyo Excel original todavía tiene contenido."""
        fields = ("id", "user_id", "plant_id", "category_id", "original_file_id", "status", "processed_at")
        return list(Load.objects.filter(original_file_id__in=self._stored().values("pk")).only(*fields))

    def usage(self, file_ids: set[int] | None = None) -> tuple[int, int]:
        """Cantidad de originales guardados y bytes que ocupan."""
        files = self._stored()
        if file_ids is not None:
            files = files.filter(pk__in=file_ids)
        total = files.aggregate(count=Count("pk"), size=Sum("size"))
        return total["count"], total["size"] or 0

    def names(self, file_ids: set[int]) -> dict[int, str]:
        return dict(FileRecord.objects.filter(pk__in=file_ids).values_list("pk", "name"))

    def clear_content(self, file_id: int, moment) -> bool:
        """Borra el Excel y conserva su registro; False si ya se había borrado."""
        files = FileRecord.objects.filter(pk=file_id, removed_at__isnull=True)
        return bool(files.update(content=b"", removed_at=moment))
