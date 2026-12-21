# Registro de cargas pendientes: guarda el Excel original sin procesarlo.

import json
from dataclasses import dataclass
from datetime import date

from django.db import transaction

from apps.uploads.models import Load
from apps.uploads.repositories import LoadRepository
from core.interfaces import AuditEntry, AuditLogger, FileStorage
from core.models import Category, FileRecord, Plant
from core.modules import Module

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


@dataclass(frozen=True)
class PendingUpload:
    file: FileRecord
    loads: list[Load]
    plants: str
    category: str

    @property
    def load(self) -> Load:
        return self.loads[0]

    @property
    def period_text(self) -> str:
        loads = sorted(self.loads, key=lambda load: load.period_start or date.min)
        return ", ".join(dict.fromkeys(load.period_text for load in loads))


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

    def pending(self, user) -> list[PendingUpload]:
        """Cargas pendientes del usuario, agrupadas por archivo."""
        groups: dict[int, list[Load]] = {}
        for load in self.loads.pending(user.pk):
            groups.setdefault(load.original_file_id, []).append(load)
        return self._describe(groups)

    def find_pending(self, user, file_id: int) -> PendingUpload | None:
        loads = self.loads.pending_by_file(user.pk, file_id)
        return self._describe({file_id: loads})[0] if loads else None

    @transaction.atomic
    def discard(self, upload: PendingUpload, user) -> None:
        self._log(user, "descartar_carga", upload)
        self.loads.delete(upload.loads)
        self.storage.delete(upload.file.pk)

    def _describe(self, groups: dict[int, list[Load]]) -> list[PendingUpload]:
        files = self.loads.files(set(groups))
        plants = dict(Plant.objects.values_list("pk", "name"))
        categories = dict(Category.objects.values_list("pk", "name"))
        return [
            PendingUpload(
                file=files[file_id],
                loads=loads,
                plants=", ".join(sorted({plants[load.plant_id] for load in loads})),
                category=categories[loads[0].category_id],
            )
            for file_id, loads in groups.items()
        ]

    def _log(self, user, action: str, upload: PendingUpload) -> None:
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
            ", ".join(str(load.pk) for load in upload.loads)[:50],
            new_value=json.dumps(details, ensure_ascii=False),
        )
        self.audit.log(entry)
