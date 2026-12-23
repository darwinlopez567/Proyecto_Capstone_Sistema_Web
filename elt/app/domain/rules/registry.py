# Registro de tipos de regla: asocia el código guardado en config.regla con su clase.

from app.domain.models import RuleConfig
from app.domain.rules.base import Rule
from app.domain.rules.context import RuleContext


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

    def build(self, config: RuleConfig, context: RuleContext | None = None) -> Rule:
        rule_class = self._types.get(config.rule_type)
        if rule_class is None:
            raise UnknownRuleTypeError(f"Tipo de regla desconocido: {config.rule_type}")
        return rule_class(config, context)

    def for_file(self, config: RuleConfig, present: set[str]) -> RuleConfig | None:
        """Ajusta la regla a las columnas que trae el archivo; None si no se aplica."""
        rule_class = self._types.get(config.rule_type)
        return config if rule_class is None else rule_class.for_file(config, present)

    def available(self) -> dict[str, str]:
        """Tipos disponibles con su descripción (para el menú del administrador)."""
        return {code: cls.description for code, cls in sorted(self._types.items())}

    def catalog(self) -> list[dict]:
        """Detalle de cada tipo para armar el formulario de configuración."""
        return [
            {
                "codigo": code,
                "descripcion": cls.description,
                "etapa": "una_columna" if cls.stage == 1 else "entre_columnas",
                "parametros": cls.parameters,
                "obligatorios": list(cls.required_parameters),
                "min_columnas": cls.min_columns,
                "max_columnas": cls.max_columns,
            }
            for code, cls in sorted(self._types.items())
        ]


registry = RuleRegistry()
