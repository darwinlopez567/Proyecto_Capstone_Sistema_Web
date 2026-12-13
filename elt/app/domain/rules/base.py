"""Clase base de todas las reglas de validación (principio abierto/cerrado).

Cada tipo de regla es una clase que hereda de Rule e implementa validar().
Agregar un tipo nuevo no modifica los existentes: solo se registra en el registro.
"""

from abc import ABC, abstractmethod

import pandas as pd

from app.domain.models import RuleConfig, Violation

# Columna interna con el número de fila del Excel, para reportar errores.
ROW_NUMBER = "__fila__"


# Etapas de ejecución. El orden es fijo: estructura, una columna, entre columnas.
SINGLE_COLUMN = 1
CROSS_COLUMN = 2


class Rule(ABC):
    """Regla configurable: recibe su configuración y valida un DataFrame."""

    code: str = ""
    description: str = ""
    stage: int = SINGLE_COLUMN

    def __init__(self, config: RuleConfig):
        self.config = config

    @abstractmethod
    def validar(self, data: pd.DataFrame) -> list[Violation]:
        """Devuelve las violaciones encontradas (lista vacía si todo cumple)."""

    def violation(self, row: int | None, column: str | None, value, reason: str, correction=None):
        """Crea una violación con la severidad y el mensaje configurados."""
        message = self.config.message or reason
        return Violation(
            row=row,
            column=column,
            severity=self.config.severity,
            reason=message,
            value=None if value is None else str(value),
            correction=correction,
            rule_id=self.config.rule_id,
        )
