"""Motor de reglas: una clase por tipo de regla y un registro de tipos.

Importar este paquete registra todos los tipos disponibles.
"""

from app.domain.rules import single_column  # noqa: F401
from app.domain.rules.base import ROW_NUMBER, Rule
from app.domain.rules.registry import RuleRegistry, UnknownRuleTypeError, registry
from app.domain.rules.single_column import compliance_value, required  # noqa: F401

__all__ = ["ROW_NUMBER", "Rule", "RuleRegistry", "UnknownRuleTypeError", "registry"]
