# Reproceso de los datos guardados con otra versión de reglas (HU-22): primero se compara y el
# administrador decide si el resultado nuevo reemplaza al anterior.

import json
import tempfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import BinaryIO

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.history.models import Reprocess, ReprocessProblem, ReprocessRow
from apps.history.repositories import ReprocessRepository
from apps.rules.models import RuleVersion
from apps.rules.rule_types import get_type
from core.infrastructure import MAX_ROWS, EltClient, EltUnavailableError, write_xlsx
from core.interfaces import AuditEntry, AuditLogger
from core.models import Category
from core.modules import Module

Status = Reprocess.Status
IN_MEMORY = 20 * 1024 * 1024
NO_ANSWER = "El servicio de procesamiento no respondió. No se cambió ningún dato."
SYSTEM_CHECK = "Revisión básica del sistema"
HEADERS = ["Planta", "Archivo", "Fila del Excel", "Antes", "Después", "Motivo"]


class ReprocessRunningError(Exception):
    """La categoría ya tiene un reproceso en marcha."""


@dataclass
class PlantResult:
    """Suma de las cargas de una planta."""

    plant: str
    rows: int = 0
    valid_before: int = 0
    valid_after: int = 0
    warnings_before: int = 0
    warnings_after: int = 0
    recovered: int = 0
    rejected: int = 0
    versions: set[int] = field(default_factory=set)

    @property
    def previous_rules(self) -> str:
        return ", ".join(f"v{number}" for number in sorted(self.versions)) or "Sin reglas"


@dataclass(frozen=True)
class ProblemResult:
    column: str
    rule: str
    before: int
    after: int

    @property
    def difference(self) -> int:
        return self.after - self.before


@dataclass(frozen=True)
class ChangedRow:
    plant: str
    file: str
    number: int
    was_valid: bool
    reason: str


@dataclass(frozen=True)
class Comparison:
    loads: int
    total: PlantResult
    plants: list[PlantResult]
    problems: list[ProblemResult]

    @property
    def has_changes(self) -> bool:
        return bool(self.total.recovered or self.total.rejected)


COUNTS = ("rows", "valid_before", "valid_after", "warnings_before", "warnings_after", "recovered", "rejected")


class ReprocessService:
    def __init__(self, reprocesses: ReprocessRepository, elt: EltClient, audit: AuditLogger):
        self.reprocesses = reprocesses
        self.elt = elt
        self.audit = audit

    def options(self) -> dict[int, dict]:
        """Categorías con datos guardados y reglas publicadas, para armar el formulario."""
        saved = self.reprocesses.saved_data()
        result: dict[int, dict] = {}
        for version in self.reprocesses.published_versions():
            if version.category_id not in saved:
                continue
            item = result.setdefault(version.category_id, saved[version.category_id] | {"versions": []})
            item["versions"].append(
                {
                    "id": version.pk,
                    "number": version.number,
                    "current": version.is_current,
                    "published": f"{timezone.localtime(version.published_at):%d/%m/%Y}",
                    "notes": version.notes or "",
                }
            )
        return result

    def start(self, category: Category, version: RuleVersion, user) -> Reprocess:
        if self.reprocesses.running(category):
            raise ReprocessRunningError
        try:
            with transaction.atomic():
                reprocess = self.reprocesses.create(category, version, user)
        except IntegrityError as error:
            raise ReprocessRunningError from error
        self._log(user, "comparar_reproceso", reprocess)
        try:
            self.elt.compare_reprocess(reprocess.pk)
        except EltUnavailableError:
            self.reprocesses.change_status(reprocess, Status.PENDING, Status.FAILED, NO_ANSWER)
        return reprocess

    def apply(self, reprocess: Reprocess, user) -> None:
        """Pide al ELT guardar el resultado comparado; responde enseguida y sigue en segundo plano."""
        self.elt.apply_reprocess(reprocess.pk)
        self._log(user, "aplicar_reproceso", reprocess)

    def discard(self, reprocess: Reprocess, user) -> bool:
        if not self.reprocesses.change_status(reprocess, Status.COMPARED, Status.DISCARDED):
            return False
        self._log(user, "descartar_reproceso", reprocess)
        return True

    def comparison(self, reprocess: Reprocess) -> Comparison | None:
        """Resultado antes y después; None si la comparación no llegó a terminar."""
        loads = self.reprocesses.loads(reprocess)
        if not loads:
            return None
        names = self.reprocesses.plant_names()
        numbers = self.reprocesses.version_numbers(
            {item.previous_rule_version_id for item in loads if item.previous_rule_version_id}
        )
        total, plants = PlantResult("Total"), {}
        for item in loads:
            plant_id = item.load.plant_id
            plant = plants.setdefault(plant_id, PlantResult(names.get(plant_id, "—")))
            for name in COUNTS:
                setattr(plant, name, getattr(plant, name) + getattr(item, name))
                setattr(total, name, getattr(total, name) + getattr(item, name))
            if item.previous_rule_version_id in numbers:
                plant.versions.add(numbers[item.previous_rule_version_id])
        return Comparison(
            loads=len(loads),
            total=total,
            plants=sorted(plants.values(), key=lambda plant: plant.plant),
            problems=self._problems(reprocess),
        )

    def describe_rows(self, rows: Iterable[ReprocessRow]) -> list[ChangedRow]:
        rows = list(rows)
        plants = self.reprocesses.plant_names()
        files = self.reprocesses.file_names(
            {row.load.original_file_id for row in rows if row.load.original_file_id}
        )
        return [
            ChangedRow(
                plant=plants.get(row.load.plant_id, "—"),
                file=files.get(row.load.original_file_id, "Sin archivo"),
                number=row.number,
                was_valid=row.was_valid,
                reason=row.reason,
            )
            for row in rows
        ]

    def export(self, reprocess: Reprocess, user) -> BinaryIO:
        """Excel con todas las filas que cambian de resultado."""
        rows = self.reprocesses.changed_rows(reprocess)[: MAX_ROWS - 1]
        file = tempfile.SpooledTemporaryFile(max_size=IN_MEMORY)  # noqa: SIM115
        write_xlsx(file, "Filas que cambian", HEADERS, self._export_rows(rows))
        file.seek(0)
        self._log(user, "descargar_reproceso", reprocess)
        return file

    def _export_rows(self, rows) -> Iterator[list]:
        for row in self.describe_rows(rows):
            before, after = ("Válida", "Rechazada") if row.was_valid else ("Rechazada", "Válida")
            yield [row.plant, row.file, row.number, before, after, row.reason]

    def _problems(self, reprocess: Reprocess) -> list[ProblemResult]:
        """Solo los motivos cuya cantidad de filas cambia; primero los que más cambian."""
        found = [
            ProblemResult(item.column or "—", _rule_label(item), item.rows_before, item.rows_after)
            for item in reprocess.problems.all()
            if item.rows_before != item.rows_after
        ]
        return sorted(found, key=lambda item: (-abs(item.difference), item.column, item.rule))

    def _log(self, user, action: str, reprocess: Reprocess) -> None:
        details = {"Categoría": reprocess.category.name, "Reglas": f"v{reprocess.rule_version.number}"}
        self.audit.log(
            AuditEntry(
                user.pk,
                Module.HISTORY,
                action,
                "reproceso",
                str(reprocess.pk),
                new_value=json.dumps(details, ensure_ascii=False),
            )
        )


def _rule_label(problem: ReprocessProblem) -> str:
    if problem.rule_type is None:
        return SYSTEM_CHECK
    rule_type = get_type(problem.rule_type)
    return rule_type.label if rule_type else problem.rule_type
