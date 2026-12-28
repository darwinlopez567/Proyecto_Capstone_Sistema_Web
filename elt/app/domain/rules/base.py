# Clase base de todas las reglas de validación (principio abierto/cerrado).

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import replace
from enum import Enum, auto

import pandas as pd

from app.domain.models import RuleConfig, Violation
from app.domain.rules.context import RuleContext
from app.domain.values import is_blank

# Columna interna con el número de fila del Excel, para reportar errores.
ROW_NUMBER = "__fila__"

# Etapas de ejecución. El orden es fijo: estructura, una columna, entre columnas.
SINGLE_COLUMN = 1
CROSS_COLUMN = 2


class MissingColumns(Enum):
    """Qué hace una regla si el Excel no trae alguna de sus columnas."""

    USE_PRESENT = auto()  # revisa las que sí vinieron
    SKIP_RULE = auto()  # necesita todas: no se aplica
    HANDLED = auto()  # la regla lo resuelve sola


class InvalidRuleConfigError(ValueError):
    pass


class Rule(ABC):
    """Regla configurable: recibe su configuración y valida un DataFrame."""

    code: str = ""
    description: str = ""
    stage: int = SINGLE_COLUMN
    # Parámetros que el administrador llena: nombre -> explicación.
    parameters: dict[str, str] = {}
    required_parameters: tuple[str, ...] = ()
    min_columns: int = 1
    max_columns: int | None = None
    missing_columns: MissingColumns = MissingColumns.USE_PRESENT

    def __init__(self, config: RuleConfig, context: RuleContext | None = None):
        self.config = config
        self.context = context or RuleContext()
        self.check_config()

    @classmethod
    def for_file(cls, config: RuleConfig, present: set[str]) -> RuleConfig | None:
        """Configuración ajustada a las columnas del archivo; None si la regla no se aplica."""
        if cls.missing_columns is MissingColumns.HANDLED:
            return config
        columns = [column for column in config.columns if column in present]
        if len(columns) == len(config.columns):
            return config
        if cls.missing_columns is MissingColumns.SKIP_RULE or not columns:
            return None
        return replace(config, columns=columns)

    @property
    def params(self) -> dict:
        return self.config.params

    def check_config(self) -> None:
        """Revisa columnas y parámetros antes de usar la regla."""
        count = len(self.config.columns)
        if count < self.min_columns:
            raise InvalidRuleConfigError(
                f"La regla '{self.code}' necesita al menos {self.min_columns} columna(s)"
            )
        if self.max_columns is not None and count > self.max_columns:
            raise InvalidRuleConfigError(
                f"La regla '{self.code}' admite máximo {self.max_columns} columna(s)"
            )
        missing = [p for p in self.required_parameters if self.params.get(p) in (None, "", [])]
        if missing:
            raise InvalidRuleConfigError(f"La regla '{self.code}' necesita: {', '.join(missing)}")

    @abstractmethod
    def validar(self, data: pd.DataFrame) -> list[Violation]:
        """Devuelve las violaciones encontradas (lista vacía si todo cumple)."""

    def filled_cells(self, data: pd.DataFrame, column: str) -> Iterator[tuple[int, object]]:
        """Recorre las celdas con valor; las vacías las revisa la regla de obligatorio."""
        for row, value in zip(data[ROW_NUMBER], data[column], strict=True):
            if not is_blank(value):
                yield row, value

    def violation(self, row: int | None, column: str | None, value, reason: str, correction=None):
        """Crea una violación con la severidad y el mensaje configurados."""
        message = self.config.message or reason
        return Violation(
            row=row,
            column=column,
            severity=self.config.severity,
            reason=message,
            value=_shown(value),
            correction=correction,
            rule_id=self.config.rule_id,
        )


def _shown(value) -> str | None:
    """Texto de la celda para el archivo de errores; una celda vacía queda vacía, no como "nan"."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return None
    return str(value)
