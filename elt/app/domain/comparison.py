# Comparación entre el resultado guardado de una carga y el que daría otra versión de reglas (HU-22).

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field

from app.domain.models import RuleConfig, Severity, Violation

MAX_REASON = 1000


@dataclass(frozen=True)
class RowChange:
    """Fila que cambia de resultado, con los motivos por los que se rechaza o se rechazaba."""

    row: int
    was_valid: bool
    reason: str


# Columna y tipo de regla; sin tipo cuando la revisión es propia del sistema.
ProblemKey = tuple[str | None, str | None]


@dataclass
class LoadComparison:
    rows: int
    valid_before: int
    valid_after: int
    warnings_before: int
    warnings_after: int
    changes: list[RowChange] = field(default_factory=list)
    # Filas rechazadas por cada problema, antes y después.
    problems: dict[ProblemKey, tuple[int, int]] = field(default_factory=dict)

    @property
    def rejected_now(self) -> list[int]:
        return [change.row for change in self.changes if change.was_valid]

    @property
    def recovered(self) -> list[int]:
        return [change.row for change in self.changes if not change.was_valid]


def compare(
    before: dict[int, bool],
    old: list[Violation],
    new: list[Violation],
    old_types: dict[int, str],
    new_rules: Iterable[RuleConfig],
) -> LoadComparison:
    """`before` dice qué filas vigentes eran válidas; las demás filas no se comparan."""
    old = [v for v in old if v.row in before]
    new = [v for v in new if v.row in before]
    rejected = {v.row for v in new if v.severity == Severity.ERROR}
    after = {row: row not in rejected for row in before}
    old_reasons, new_reasons = _reasons(old), _reasons(new)
    changes = [
        RowChange(row, valid, (new_reasons if valid else old_reasons).get(row, "")[:MAX_REASON])
        for row, valid in sorted(before.items())
        if after[row] != valid
    ]
    new_types = {rule.rule_id: rule.rule_type for rule in new_rules}
    counts_before, counts_after = _problems(old, old_types), _problems(new, new_types)
    return LoadComparison(
        rows=len(before),
        valid_before=sum(before.values()),
        valid_after=sum(after.values()),
        warnings_before=_warnings(old, before),
        warnings_after=_warnings(new, after),
        changes=changes,
        problems={
            key: (counts_before.get(key, 0), counts_after.get(key, 0))
            for key in counts_before.keys() | counts_after.keys()
        },
    )


def _reasons(violations: list[Violation]) -> dict[int, str]:
    found: dict[int, list[str]] = defaultdict(list)
    for v in violations:
        if v.severity == Severity.ERROR:
            found[v.row].append(f"{v.column}: {v.reason}" if v.column else v.reason)
    return {row: " · ".join(dict.fromkeys(texts)) for row, texts in found.items()}


def _problems(violations: list[Violation], types: dict[int, str]) -> dict[ProblemKey, int]:
    rows: dict[ProblemKey, set[int]] = defaultdict(set)
    for v in violations:
        if v.severity == Severity.ERROR:
            rows[(v.column, types.get(v.rule_id))].add(v.row)
    return {key: len(found) for key, found in rows.items()}


def _warnings(violations: list[Violation], valid: dict[int, bool]) -> int:
    return len({v.row for v in violations if v.severity == Severity.WARNING and valid[v.row]})
