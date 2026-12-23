# Registro de cargas pendientes: guarda el Excel original sin procesarlo.

import json
from dataclasses import dataclass
from datetime import date

from django.db import transaction

from apps.uploads.repositories import LoadRepository
from core.interfaces import AuditEntry, AuditLogger, FileStorage
from core.models import Category, Plant
from core.modules import Module

from .groups import UploadGroup, group_uploads

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
XLSM = "application/vnd.ms-excel.sheet.macroEnabled.12"


@dataclass(frozen=True)
class NewUpload:
    plants: list[Plant]
    category: Category
    ranges: list[tuple[date, date]]
    is_historic: bool
    file_name: str
    content: bytes


class UploadService:
    def __init__(self, loads: LoadRepository, storage: FileStorage, audit: AuditLogger):
        self.loads = loads
        self.storage = storage
        self.audit = audit

    @transaction.atomic
    def register(self, data: NewUpload, user) -> int:
        """Guarda el archivo, crea las cargas pendientes y devuelve el identificador del archivo."""
        content_type = XLSM if data.file_name.lower().endswith(".xlsm") else XLSX
        file_id = self.storage.save(data.file_name, data.content, content_type)
        self.loads.create_pending(
            [plant.pk for plant in data.plants],
            category_id=data.category.pk,
            ranges=[(None, None)] if data.is_historic else data.ranges,
            is_historic=data.is_historic,
            user_id=user.pk,
            original_file_id=file_id,
        )
        self._log(user, "registrar_carga", self.find_pending(user, file_id))
        return file_id

    def pending(self, user) -> list[UploadGroup]:
        """Cargas pendientes del usuario, agrupadas por archivo."""
        return group_uploads(self.loads, self.loads.pending(user.pk))

    def find_pending(self, user, file_id: int) -> UploadGroup | None:
        found = group_uploads(self.loads, self.loads.pending_by_file(user.pk, file_id))
        return found[0] if found else None

    @transaction.atomic
    def discard(self, upload: UploadGroup, user) -> None:
        self._log(user, "descartar_carga", upload)
        self.loads.delete(upload.loads)
        self.storage.delete(upload.file.pk)

    def _log(self, user, action: str, upload: UploadGroup) -> None:
        details = {
            "Archivo": upload.file.name,
            "Plantas": upload.plants,
            "Categoría": upload.category,
            "Datos a ejecutar": upload.period_text,
        }
        entry = AuditEntry(
            user.pk,
            Module.UPLOADS,
            action,
            "carga",
            upload.load_ids,
            new_value=json.dumps(details, ensure_ascii=False),
        )
        self.audit.log(entry)
