# Modelos del dominio ELT: configuración de una categoría y resultados de validación.

import re
from dataclasses import dataclass, field
from enum import StrEnum

# Columnas numéricas que solo repiten la fecha, no son índices.
CALENDAR_COLUMN = re.compile(r"(?:n[°º.]?\s*)?(?:año|mes|semana|día|dia)", re.IGNORECASE)


class StructureNotReadyError(ValueError):
    """La categoría no tiene una estructura vigente."""


class Severity(StrEnum):
    ERROR = "ERROR"
    WARNING = "ADVERTENCIA"


class DataType(StrEnum):
    TEXT = "TEXTO"
    NUMBER = "NUMERO"
    DATE = "FECHA"
    COMPLIANCE = "CNC"


@dataclass(frozen=True)
class ColumnSpec:
    """Una columna esperada en el Excel de la categoría."""

    name: str
    order: int
    data_type: DataType
    required: bool = False
    role: str | None = None


@dataclass(frozen=True)
class AnalysisSpec:
    """Un análisis: su columna de resultado y su columna de cumplimiento C/NC."""

    analysis_id: int
    name: str
    result_column: str | None
    compliance_column: str | None


@dataclass(frozen=True)
class RuleConfig:
    """Regla configurada por el administrador (tipo, columnas, parámetros)."""

    rule_type: str
    columns: list[str]
    params: dict = field(default_factory=dict)
    severity: Severity = Severity.ERROR
    message: str = ""
    rule_id: int | None = None


@dataclass(frozen=True)
class CategoryConfig:
    """Todo lo que el motor necesita saber de una categoría para procesar una carga."""

    category_id: int
    name: str
    structure_version_id: int
    columns: list[ColumnSpec]
    analyses: list[AnalysisSpec]
    rules: list[RuleConfig] = field(default_factory=list)
    rule_version_id: int | None = None
    sheet_name: str | None = None
    header_row: int = 1
    catalogs: dict[str, list[str]] = field(default_factory=dict)
    is_indicator: bool = False

    @property
    def index_columns(self) -> list[str]:
        """Índices de una categoría de indicadores: sus columnas numéricas sin rol."""
        if not self.is_indicator:
            return []
        return [
            c.name
            for c in self.columns
            if c.data_type == DataType.NUMBER and not c.role and not CALENDAR_COLUMN.fullmatch(c.name.strip())
        ]

    @property
    def date_label(self) -> str:
        return "fecha" if self.is_indicator else "fecha de muestreo"

    def column_by_role(self, role: str) -> str | None:
        return next((c.name for c in self.columns if c.role == role), None)

    def roles(self) -> dict[str, str]:
        return {c.role: c.name for c in self.columns if c.role}


@dataclass(frozen=True)
class Violation:
    """Un error o advertencia en una fila y columna, con su motivo y corrección."""

    row: int | None
    column: str | None
    severity: Severity
    reason: str
    value: str | None = None
    correction: str | None = None
    rule_id: int | None = None
