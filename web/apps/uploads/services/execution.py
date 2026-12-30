# Ejecución de las cargas de un archivo: la pide al ELT y resume su avance y resultado (HU-17).

import json
from dataclasses import dataclass

from django.utils import timezone

from apps.uploads.models import Load
from apps.uploads.repositories import LoadRepository
from core.infrastructure import EltClient
from core.interfaces import AuditEntry, AuditLogger
from core.modules import Module

from .closing import closed_periods
from .groups import UploadGroup, group_uploads
from .limits import upload_limits

BADGES = {
    Load.Status.PROCESSING: "blue",
    Load.Status.VALID: "green",
    Load.Status.WITH_ERRORS: "amber",
    Load.Status.NOT_RUN: "red",
    Load.Status.FAILED: "red",
}


class ExecutionNotAllowedError(Exception):
    """La carga ya no se puede ejecutar; el mensaje se muestra al usuario."""


@dataclass(frozen=True)
class LoadOutcome:
    load: Load
    plant: str
    tone: str
    label: str
    no_data: bool


@dataclass(frozen=True)
class Execution(UploadGroup):
    """Avance y resultado de todas las cargas de un archivo."""

    @property
    def is_running(self) -> bool:
        return self._any(Load.Status.PROCESSING)

    @property
    def can_retry(self) -> bool:
        return not self.is_running and self._any(Load.Status.FAILED)

    @property
    def status(self) -> str:
        """El estado que más atención necesita representa a todo el archivo."""
        order = (
            Load.Status.PROCESSING,
            Load.Status.FAILED,
            Load.Status.WITH_ERRORS,
            Load.Status.VALID,
            Load.Status.NOT_RUN,
        )
        return next(status for status in order if self._any(status))

    @property
    def status_label(self) -> str:
        return Load.Status(self.status).label

    @property
    def tone(self) -> str:
        return BADGES[self.status]

    @property
    def progress(self) -> int:
        return round(sum(load.progress for load in self.loads) / len(self.loads))

    @property
    def step(self) -> str:
        """Paso de la carga que se está procesando ahora."""
        running = [load for load in self.loads if load.status == Load.Status.PROCESSING]
        return max(running, key=lambda load: load.progress).message or "" if running else ""

    @property
    def saved_rows(self) -> int:
        return sum(load.valid_rows or 0 for load in self.loads if load.is_processed)

    @property
    def total_rows(self) -> int:
        return self._sum("total_rows")

    @property
    def error_rows(self) -> int:
        return self._sum("rejected_rows")

    @property
    def warning_rows(self) -> int:
        return self._sum("warning_rows")

    @property
    def outcomes(self) -> list[LoadOutcome]:
        return [self._outcome(load) for load in self.loads]

    def _outcome(self, load: Load) -> LoadOutcome:
        # Que una planta no venga en el Excel no es un problema si las demás se cargaron.
        others = any(other.is_processed for other in self.loads)
        no_data = load.status == Load.Status.NOT_RUN and not load.total_rows and others
        plant = self.plant_names[load.plant_id]
        if no_data:
            return LoadOutcome(load, plant, "gray", "Sin datos", True)
        return LoadOutcome(load, plant, BADGES[load.status], load.get_status_display(), False)

    def _any(self, status: str) -> bool:
        return any(load.status == status for load in self.loads)

    def _sum(self, field: str) -> int:
        return sum(getattr(load, field) or 0 for load in self.loads)


class ExecutionService:
    def __init__(self, loads: LoadRepository, elt: EltClient, audit: AuditLogger):
        self.loads = loads
        self.elt = elt
        self.audit = audit

    def recent(self, user, limit: int = 5) -> list[Execution]:
        """Últimos archivos que el usuario ejecutó."""
        file_ids = self.loads.recent_executed_files(user.pk, limit)
        return group_uploads(self.loads, self.loads.executed(user.pk, file_ids), Execution)

    def find(self, user, file_id: int) -> Execution | None:
        found = group_uploads(self.loads, self.loads.executed(user.pk, [file_id]), Execution)
        return found[0] if found else None

    def start(self, upload: UploadGroup, user) -> None:
        self._check_allowed(upload, user)
        self.elt.process_file(upload.file.pk)
        details = {
            "Archivo": upload.file.name,
            "Plantas": upload.plants,
            "Categoría": upload.category,
            "Datos a ejecutar": upload.period_text,
        }
        self.audit.log(
            AuditEntry(
                user.pk,
                Module.UPLOADS,
                "ejecutar_carga",
                "carga",
                upload.load_ids,
                new_value=json.dumps(details, ensure_ascii=False),
            )
        )

    def _check_allowed(self, upload: UploadGroup, user) -> None:
        # Desde que se subió el archivo pudieron cambiar las plantas o los históricos del usuario.
        if not all(user.can_access_plant(load.plant_id) for load in upload.loads):
            raise ExecutionNotAllowedError("Ya no tiene asignada la planta de esta carga.")
        if not upload.load.is_historic:
            self._check_open(upload, user)
            return
        limits = upload_limits(user, [load.plant_id for load in upload.loads])
        for load in upload.loads:
            used = limits.historic_used.get((load.plant_id, load.category_id), 0)
            # Una carga fallida no cuenta como intento, pero al repetirla vuelve a ocupar uno.
            used += load.status == Load.Status.FAILED
            if limits.max_historic is not None and used > limits.max_historic:
                raise ExecutionNotAllowedError(
                    f"{upload.plant_names[load.plant_id]} ya usó sus {limits.max_historic} cargas históricas "
                    "de esta categoría. Pida al administrador que la ejecute."
                )

    def _check_open(self, upload: UploadGroup, user) -> None:
        closed = closed_periods(user, timezone.localdate())
        names = {
            upload.plant_names[load.plant_id]
            for load in upload.loads
            if closed.is_closed((load.plant_id, load.category_id), load.period_start, load.period_end)
        }
        if names:
            raise ExecutionNotAllowedError(
                f"El periodo se cerró antes de ejecutar esta carga: {', '.join(sorted(names))}. "
                "Pida la reapertura en «Monitoreo y alertas», pestaña «Pedir reapertura»."
            )
