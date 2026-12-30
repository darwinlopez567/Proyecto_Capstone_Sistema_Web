# Conservación de los Excel originales (HU-25). Las filas cargadas no se borran nunca.

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime

from django.db import transaction

from apps.uploads.models import Load
from apps.uploads.repositories import OriginalFileRepository
from core.interfaces import AuditEntry, AuditLogger
from core.modules import Module
from core.parameters import get_int_parameter

KEEP_LAST = "conservar_solo_ultimo_excel"
UNFINISHED = (Load.Status.PENDING, Load.Status.PROCESSING, Load.Status.FAILED)


def keeps_only_last() -> bool:
    return get_int_parameter(KEEP_LAST, 1) == 1


@dataclass(frozen=True)
class StorageUsage:
    files: int
    size: int
    removable_files: int
    removable_size: int


def _finished_order(load: Load) -> tuple:
    return (load.processed_at is not None, load.processed_at and load.processed_at.timestamp(), load.pk)


def removable_files(loads: list[Load]) -> set[int]:
    """Originales que ya no hacen falta: hay otro posterior del mismo usuario, planta y categoría."""
    latest: dict[tuple, Load] = {}
    last_success: dict[tuple, int] = defaultdict(int)
    for load in loads:
        if load.is_processed:
            key = (load.user_id, load.plant_id, load.category_id)
            latest[key] = max(latest.get(key, load), load, key=_finished_order)
            owner = (load.user_id, load.category_id)
            last_success[owner] = max(last_success[owner], load.pk)
    with_data = {load.original_file_id for load in loads if load.is_processed}
    needed = {load.original_file_id for load in latest.values()}
    for load in loads:
        rejected = load.status == Load.Status.NOT_RUN and load.original_file_id not in with_data
        if load.status in UNFINISHED or (rejected and load.pk > last_success[load.user_id, load.category_id]):
            needed.add(load.original_file_id)
    return {load.original_file_id for load in loads} - needed


class RetentionService:
    def __init__(self, files: OriginalFileRepository, audit: AuditLogger):
        self.files = files
        self.audit = audit

    def usage(self) -> StorageUsage:
        return StorageUsage(*self.files.usage(), *self.files.usage(removable_files(self.files.loads())))

    def clean(self, moment: datetime) -> int:
        """Borra los originales reemplazados y devuelve cuántos fueron."""
        if not keeps_only_last():
            return 0
        file_ids = removable_files(self.files.loads())
        names = self.files.names(file_ids)
        return sum(self._remove(file_id, names[file_id], moment) for file_id in sorted(file_ids))

    @transaction.atomic
    def _remove(self, file_id: int, name: str, moment: datetime) -> bool:
        removed = self.files.clear_content(file_id, moment)
        if removed:
            entry = AuditEntry(
                None, Module.HISTORY, "eliminar_original", "archivo", str(file_id), new_value=name
            )
            self.audit.log(entry)
        return removed
