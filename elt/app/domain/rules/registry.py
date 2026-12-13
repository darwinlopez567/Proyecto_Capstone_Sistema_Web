"""Registro de tipos de regla: asocia el código guardado en config.regla con su clase."""

from app.domain.models import RuleConfig
from app.domain.rules.base import Rule


class UnknownRuleTypeError(ValueError):
    pass


class RuleRegistry:
    def __init__(self):
        self._types: dict[str, type[Rule]] = {}

    def register(self, rule_class: type[Rule]) -> type[Rule]:
        """Registra una clase de regla; se usa como decorador."""
        if not rule_class.code:
            raise ValueError(f"{rule_class.__name__} no define su código")
        self._types[rule_class.code] = rule_class
        return rule_class

    def build(self, config: RuleConfig) -> Rule:
        rule_class = self._types.get(config.rule_type)
        if rule_class is None:
            raise UnknownRuleTypeError(f"Tipo de regla desconocido: {config.rule_type}")
        return rule_class(config)

    def available(self) -> dict[str, str]:
        """Tipos disponibles con su descripción (para el menú del administrador)."""
        return {code: cls.description for code, cls in sorted(self._types.items())}


registry = RuleRegistry()
