# Archivos con errores (HU-18): describe cada uno, lo entrega y registra su descarga.

from dataclasses import dataclass, replace

from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.uploads.models import Load
from apps.uploads.repositories import CORRECTED, DOWNLOADED, EMAILED, PENDING, ErrorFileRepository
from core.interfaces import AuditEntry, AuditLogger, FileStorage, StoredFile
from core.models import Category, Plant
from core.modules import Module

FOLLOW_UP = {
    PENDING: ("Sin descargar", "amber"),
    DOWNLOADED: ("Descargado", "blue"),
    EMAILED: ("Enviado por correo", "purple"),
    CORRECTED: ("Corregido y recargado", "green"),
}


@dataclass(frozen=True)
class ErrorFile:
    load: Load
    original_name: str
    plant: str
    category: str
    user: str

    @property
    def name(self) -> str:
        """Un Excel genera un archivo por planta y rango: el nombre los distingue."""
        start = self.load.period_start
        parts = ["Errores", self.plant, f"{start:%Y-%m-%d}" if start else "", self.original_name]
        name = "_".join(part for part in parts if part)
        return name if name.lower().endswith(".xlsx") else f"{name.rsplit('.', 1)[0]}.xlsx"

    @property
    def follow_up(self) -> str:
        if self.load.corrected:
            return CORRECTED
        if self.load.errors_downloaded_at:
            return DOWNLOADED
        return EMAILED if self.load.emailed else PENDING

    @property
    def follow_up_badge(self) -> tuple[str, str]:
        return FOLLOW_UP[self.follow_up]


class ErrorFileService:
    def __init__(self, files: ErrorFileRepository, storage: FileStorage, audit: AuditLogger):
        self.files = files
        self.storage = storage
        self.audit = audit

    def describe(self, loads: list[Load]) -> list[ErrorFile]:
        """Completa las cargas de una página con los nombres que ve el usuario."""
        names = self.files.names({load.original_file_id for load in loads})
        plants = dict(Plant.objects.values_list("pk", "name"))
        categories = dict(Category.objects.values_list("pk", "name"))
        users = get_user_model().objects.in_bulk({load.user_id for load in loads})
        return [
            ErrorFile(
                load=load,
                original_name=names.get(load.original_file_id, "archivo.xlsx"),
                plant=plants.get(load.plant_id, "—"),
                category=categories.get(load.category_id, "—"),
                user=users[load.user_id].email if load.user_id in users else "—",
            )
            for load in loads
        ]

    def find(self, user, load_id: int) -> ErrorFile | None:
        """Archivo de errores de una carga; None si no existe o el usuario no puede verlo."""
        found = self.describe(list(self.files.visible_to(user).filter(pk=load_id)))
        return found[0] if found else None

    def download(self, user, load_id: int) -> StoredFile | None:
        error_file = self.find(user, load_id)
        if error_file is None:
            return None
        stored = replace(self.storage.get(error_file.load.error_file_id), name=error_file.name)
        # Que el administrador lo revise no significa que quien debe corregirlo ya lo tenga.
        if error_file.load.user_id == user.pk:
            self.files.mark_downloaded(load_id, timezone.now())
        self.audit.log(
            AuditEntry(
                user.pk, Module.ERRORS, "descargar_errores", "carga", str(load_id), new_value=stored.name
            )
        )
        return stored
