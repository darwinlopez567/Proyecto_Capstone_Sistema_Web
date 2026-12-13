"""Motor de validación: ejecuta las reglas en el orden fijo del sistema.

1. Reglas que salen de la estructura (columnas obligatorias y columnas C/NC).
2. Reglas de una columna configuradas por el administrador.
3. Reglas entre columnas configuradas por el administrador.
"""

from dataclasses import dataclass, field

import pandas as pd

from app.domain.models import CategoryConfig, DataType, RuleConfig, Severity, Violation
from app.domain.rules import RuleRegistry
from app.domain.rules.base import CROSS_COLUMN, SINGLE_COLUMN


@dataclass
class ValidationReport:
    violations: list[Violation] = field(default_factory=list)

    def rows_with_errors(self) -> set[int]:
        return {v.row for v in self.violations if v.severity == Severity.ERROR and v.row is not None}

    def rows_with_warnings(self) -> set[int]:
        return {v.row for v in self.violations if v.severity == Severity.WARNING and v.row is not None}


def structure_rules(config: CategoryConfig) -> list[RuleConfig]:
    """Reglas implícitas que se derivan de la estructura configurada."""
    rules = []
    required = [c.name for c in config.columns if c.required]
    if required:
        rules.append(RuleConfig("obligatorio", required, message=""))
    compliance = [c.name for c in config.columns if c.data_type == DataType.COMPLIANCE]
    if compliance:
        rules.append(RuleConfig("valor_cumplimiento", compliance, message=""))
    return rules


class ValidationEngine:
    def __init__(self, registry: RuleRegistry):
        self._registry = registry

    def validate(self, data: pd.DataFrame, config: CategoryConfig) -> ValidationReport:
        report = ValidationReport()
        configured = [self._registry.build(rule) for rule in config.rules]
        stages = [
            [self._registry.build(rule) for rule in structure_rules(config)],
            [rule for rule in configured if rule.stage == SINGLE_COLUMN],
            [rule for rule in configured if rule.stage == CROSS_COLUMN],
        ]
        for stage in stages:
            for rule in stage:
                report.violations.extend(rule.validar(data))
        return report
