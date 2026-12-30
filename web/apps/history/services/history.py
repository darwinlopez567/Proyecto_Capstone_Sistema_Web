# Histórico de cargas (HU-21): describe cada carga y entrega su archivo original.

from dataclasses import dataclass

from django.contrib.auth import get_user_model

from apps.history.repositories import PROCESSED, WAITING, LoadHistoryRepository
from apps.uploads.models import Load
from core.interfaces import AuditEntry, AuditLogger, FileStorage, StoredFile
from core.models import Category, FileRecord, Plant
from core.modules import Module
from core.permissions import Role


@dataclass(frozen=True)
class HistoryRow:
    load: Load
    file: FileRecord | None
    plant: str
    category: str
    user: str
    structure_number: int | None
    rule_number: int | None
    can_download: bool
    no_data: bool = False  # el Excel no traía filas de esta planta, pero sí de otras

    @property
    def versions(self) -> str:
        names = {"Estructura": self.structure_number, "Reglas": self.rule_number}
        return " · ".join(f"{name} v{number}" for name, number in names.items() if number)

    @property
    def validity(self) -> tuple[str, str]:
        """Texto y color: solo una carga procesada puede estar vigente o reemplazada."""
        if self.load.status in PROCESSED:
            return ("Vigente", "green") if self.load.is_current else ("Reemplazada", "purple")
        if self.load.status in WAITING:
            return "En espera", "amber"
        if self.no_data:
            return "Sin datos", "gray"
        return "Sin efecto", "red"


class LoadHistoryService:
    def __init__(self, loads: LoadHistoryRepository, storage: FileStorage, audit: AuditLogger):
        self.loads = loads
        self.storage = storage
        self.audit = audit

    def describe(self, user, loads: list[Load]) -> list[HistoryRow]:
        """Completa las cargas de una página con sus nombres, versiones y permiso de descarga."""
        file_ids = {load.original_file_id for load in loads} - {None}
        files = self.loads.files(file_ids)
        blocked = self._blocked_files(user, loads)
        processed = self.loads.processed_files(file_ids)
        plants = dict(Plant.objects.values_list("pk", "name"))
        categories = dict(Category.objects.values_list("pk", "name"))
        users = get_user_model().objects.in_bulk({load.user_id for load in loads})
        structures = self.loads.structure_numbers({load.structure_version_id for load in loads} - {None})
        rules = self.loads.rule_numbers({load.rule_version_id for load in loads} - {None})
        return [
            HistoryRow(
                load=load,
                file=files.get(load.original_file_id),
                plant=plants.get(load.plant_id, "—"),
                category=categories.get(load.category_id, "—"),
                user=users[load.user_id].email if load.user_id in users else "—",
                structure_number=structures.get(load.structure_version_id),
                rule_number=rules.get(load.rule_version_id),
                can_download=load.original_file_id not in blocked
                and self._is_stored(files.get(load.original_file_id)),
                no_data=load.status == Load.Status.NOT_RUN
                and not load.total_rows
                and load.original_file_id in processed,
            )
            for load in loads
        ]

    def original(self, user, load_id: int) -> StoredFile | None:
        """Archivo tal como se subió; None si no existe o el usuario no puede verlo."""
        load = self.loads.visible_to(user).filter(pk=load_id).first()
        if load is None or not self.describe(user, [load])[0].can_download:
            return None
        file = self.storage.get(load.original_file_id)
        self.audit.log(
            AuditEntry(
                user.pk, Module.HISTORY, "descargar_original", "carga", str(load.pk), new_value=file.name
            )
        )
        return file

    def _is_stored(self, file: FileRecord | None) -> bool:
        return file is not None and file.removed_at is None

    def _blocked_files(self, user, loads: list[Load]) -> set[int]:
        # Un Excel puede traer filas de otras plantas: se bloquea si también se cargó para una planta
        # ajena o si lo subió un administrador, que puede cargar archivos consolidados.
        if user.allowed_plant_ids() is None:
            return set()
        admins = set(get_user_model().objects.filter(role=Role.ADMIN).values_list("pk", flat=True))
        by_admin = {load.original_file_id for load in loads if load.user_id in admins}
        file_ids = {load.original_file_id for load in loads} - {None}
        return by_admin | self.loads.files_with_hidden_loads(user, file_ids)
