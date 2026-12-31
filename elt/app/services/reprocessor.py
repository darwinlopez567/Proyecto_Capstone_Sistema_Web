# Reproceso de los datos guardados con otra versión de reglas (HU-22).
# Primero compara sin cambiar nada; al aplicar, guarda exactamente lo que se comparó.

import logging
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from app.domain.comparison import LoadComparison, compare
from app.domain.models import CategoryConfig, Violation
from app.domain.rules.base import ROW_NUMBER
from app.domain.transform import CleanData
from app.domain.validation import ValidationEngine
from app.repositories.interfaces import ReprocessInfo, StoredLoad, StoredRow, UnitOfWork
from app.services.error_report import XLSX, build_error_report
from app.services.row_evaluation import evaluate

logger = logging.getLogger(__name__)
FAILED_MESSAGE = "Ocurrió un error interno. No se cambió ningún dato."
INTERRUPTED_MESSAGE = "El servicio se reinició a mitad del proceso. No se cambió ningún dato."
STALE_MESSAGE = (
    "Los datos o los catálogos cambiaron después de la comparación. No se cambió nada: compare otra vez."
)


class StaleComparisonError(Exception):
    """Lo que se aplicaría ya no es lo que el administrador revisó."""


@dataclass
class LoadOutcome:
    """Resultado de volver a validar una carga y lo necesario para guardarlo."""

    source: StoredLoad
    before: dict[int, bool]
    comparison: LoadComparison
    violations: list[Violation]
    violations_changed: bool
    recovered: CleanData

    @property
    def has_changes(self) -> bool:
        return bool(self.comparison.changes) or self.violations_changed


class Reprocessor:
    def __init__(self, uow_factory: Callable[[], UnitOfWork], engine: ValidationEngine):
        self._uow_factory = uow_factory
        self._engine = engine

    def claim_comparison(self, reprocess_id: int) -> ReprocessInfo | None:
        return self._claim(reprocess_id, "PENDIENTE", "COMPARANDO")

    def claim_application(self, reprocess_id: int) -> ReprocessInfo | None:
        return self._claim(reprocess_id, "COMPARADO", "APLICANDO")

    def recover_interrupted(self) -> None:
        with self._uow_factory() as uow:
            uow.reprocess.fail_running(INTERRUPTED_MESSAGE)

    def compare(self, info: ReprocessInfo) -> None:
        """Valida las filas guardadas con las reglas elegidas y guarda solo la comparación."""
        try:
            with self._uow_factory() as uow:
                loads = uow.reprocess.current_loads(info.category_id)
            problems: dict = {}
            results: list[tuple[int, LoadComparison]] = []
            for outcome in self._outcomes(info, loads, "Comparando"):
                results.append((outcome.source.load.load_id, outcome.comparison))
                for key, counts in outcome.comparison.problems.items():
                    total = problems.get(key, (0, 0))
                    problems[key] = (total[0] + counts[0], total[1] + counts[1])
            with self._uow_factory() as uow:
                for load_id, result in results:
                    uow.reprocess.save_load(info.reprocess_id, load_id, result)
                uow.reprocess.save_problems(info.reprocess_id, problems)
                uow.reprocess.finish(info.reprocess_id, "COMPARADO")
        except Exception:
            logger.exception("Falló la comparación del reproceso %s", info.reprocess_id)
            self._fail(info, FAILED_MESSAGE)

    def apply(self, info: ReprocessInfo) -> None:
        """Guarda el resultado de todas las cargas o de ninguna."""
        try:
            with self._uow_factory() as uow:
                loads = uow.reprocess.compared_loads(info.reprocess_id)
            outcomes = []
            for outcome in self._outcomes(info, loads, "Revisando"):
                self._check_reviewed(info, outcome)
                outcomes.append(outcome)
            self._progress(info, 90, "Guardando los datos")
            self._save(info, outcomes)
        except StaleComparisonError:
            self._fail(info, STALE_MESSAGE)
        except Exception:
            logger.exception("Falló la aplicación del reproceso %s", info.reprocess_id)
            self._fail(info, FAILED_MESSAGE)

    def _claim(self, reprocess_id: int, status: str, next_status: str) -> ReprocessInfo | None:
        with self._uow_factory() as uow:
            return uow.reprocess.claim(reprocess_id, status, next_status)

    def _outcomes(self, info: ReprocessInfo, loads: list[StoredLoad], step: str) -> Iterator[LoadOutcome]:
        """Valida las cargas una por una, para no tener todas las filas en memoria."""
        configs: dict[int, CategoryConfig] = {}
        with self._uow_factory() as uow:
            old_types = uow.config.rule_types(info.category_id)
            for version in {item.structure_version_id for item in loads}:
                configs[version] = uow.config.reprocess_config(
                    info.category_id, version, info.rule_version_id
                )
        for position, item in enumerate(loads):
            self._progress(
                info, round(90 * position / len(loads)), f"{step} la carga {position + 1} de {len(loads)}"
            )
            yield self._outcome(item, configs[item.structure_version_id], old_types)

    def _outcome(self, item: StoredLoad, config: CategoryConfig, old_types: dict[int, str]) -> LoadOutcome:
        with self._uow_factory() as uow:
            rows = uow.raw.rows(item.load.load_id)
            old = uow.raw.violations(item.load.load_id)
        before = {row.number: row.is_valid for row in rows if row.is_current}
        # Se validan todas las filas de la carga porque una regla puede compararlas entre sí.
        evaluation = evaluate(self._engine, _table(rows, config), config, item.load.plant_name)
        violations = [v for v in evaluation.violations if v.row in before]
        comparison = compare(before, old, violations, old_types, config.rules)
        recovered = set(comparison.recovered)
        return LoadOutcome(
            source=item,
            before=before,
            comparison=comparison,
            violations=violations,
            violations_changed=_signature(violations) != _signature(v for v in old if v.row in before),
            recovered=CleanData(
                [r for r in evaluation.clean.results if r.row in recovered],
                [r for r in evaluation.clean.indexes if r.row in recovered],
            ),
        )

    def _check_reviewed(self, info: ReprocessInfo, outcome: LoadOutcome) -> None:
        load_id = outcome.source.load.load_id
        with self._uow_factory() as uow:
            rows = uow.reprocess.row_count(info.reprocess_id, load_id)
            changes = uow.reprocess.changes(info.reprocess_id, load_id)
        reviewed = {(change.row, change.was_valid) for change in changes}
        found = {(change.row, change.was_valid) for change in outcome.comparison.changes}
        if rows != len(outcome.before) or reviewed != found:
            raise StaleComparisonError

    def _save(self, info: ReprocessInfo, outcomes: list[LoadOutcome]) -> None:
        with self._uow_factory() as uow:
            uow.loads.wait_turn()
            # Una carga pudo reemplazar estos datos mientras se validaban.
            if any(uow.raw.current_rows(o.source.load.load_id) != o.before for o in outcomes):
                raise StaleComparisonError
            for outcome in outcomes:
                if outcome.has_changes:
                    _save_outcome(uow, info, outcome)
            same = [o.source.load.load_id for o in outcomes if not o.has_changes]
            uow.loads.set_rule_version(same, info.rule_version_id)
            uow.reprocess.finish(info.reprocess_id, "APLICADO")
            rejected = sum(len(o.comparison.rejected_now) for o in outcomes)
            recovered = sum(len(o.comparison.recovered) for o in outcomes)
            uow.audit.log(
                info.user_id,
                "terminar_reproceso",
                str(info.reprocess_id),
                f"Cargas: {len(outcomes)}. Filas que pasan a válidas: {recovered}; a rechazadas: {rejected}",
                module="historico",
                entity="reproceso",
            )

    def _progress(self, info: ReprocessInfo, percent: int, message: str) -> None:
        with self._uow_factory() as uow:
            uow.reprocess.set_progress(info.reprocess_id, percent, message)

    def _fail(self, info: ReprocessInfo, message: str) -> None:
        with self._uow_factory() as uow:
            uow.reprocess.finish(info.reprocess_id, "FALLIDO", message)


def _save_outcome(uow: UnitOfWork, info: ReprocessInfo, outcome: LoadOutcome) -> None:
    load, comparison = outcome.source.load, outcome.comparison
    uow.raw.replace_violations(load.load_id, outcome.violations)
    uow.raw.set_valid(load.load_id, comparison.rejected_now, False)
    uow.raw.set_valid(load.load_id, comparison.recovered, True)
    uow.clean.retire(load.load_id, comparison.rejected_now)
    uow.clean.save(load, outcome.recovered)
    file_id = None
    if outcome.violations:
        report = build_error_report(outcome.violations)
        file_id = uow.files.save(f"Errores_{outcome.source.file_name}", report, XLSX)
    uow.loads.update_outcome(load.load_id, info.rule_version_id, file_id)


def _table(rows: list[StoredRow], config: CategoryConfig) -> pd.DataFrame:
    """Reconstruye la tabla que se leyó del Excel a partir de las filas guardadas."""
    present = {name for row in rows for name in row.data}
    columns = [c.name for c in config.columns if c.name in present]
    body = [[_restored(row.data.get(name)) for name in columns] for row in rows]
    data = pd.DataFrame(body, columns=columns, dtype=object)
    data[ROW_NUMBER] = [row.number for row in rows]
    return data


def _restored(value: str | None) -> str | datetime | None:
    """Las fechas de Excel se guardan como 2024-05-03T00:00:00; así no escribe una persona."""
    if value and len(value) >= 19 and value[4] == "-" and value[10] == "T":
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return value
    return value


def _signature(violations) -> Counter:
    return Counter((v.row, v.column, v.severity, v.reason[:500]) for v in violations)
