import pandas as pd

from app.domain.rules.base import InvalidRuleConfigError, Rule
from app.domain.rules.registry import registry
from app.domain.values import clean_text

# Roles de columna que se revisan contra su catálogo.
CATALOG_ROLES = ("NEGOCIO", "PLANTA", "LINEA", "CLASE_MUESTRA")


@registry.register
class AllowedValuesRule(Rule):
    """El valor debe estar en una lista de valores permitidos."""

    code = "lista_permitida"
    description = "Lista de valores permitidos"
    parameters = {
        "valores": "lista de valores aceptados (las columnas de negocio, planta, línea o clase de muestra "
        "usan su catálogo)",
        "distinguir_mayusculas": "true o false (por defecto false)",
    }

    def check_config(self) -> None:
        super().check_config()
        without_catalog = [c for c in self.config.columns if self._catalog(c) is None]
        if without_catalog and not self.params.get("valores"):
            raise InvalidRuleConfigError(f"Faltan los valores permitidos de: {', '.join(without_catalog)}")

    def _catalog(self, column: str) -> list[str] | None:
        """Lista del catálogo si la columna tiene rol de negocio, planta, línea o clase de muestra."""
        for role in CATALOG_ROLES:
            if self.context.roles.get(role) == column:
                return self.context.catalogs.get(role, [])
        return None

    def _key(self, value) -> str:
        text = clean_text(value)
        return text if self.params.get("distinguir_mayusculas") else text.casefold()

    def validar(self, data: pd.DataFrame) -> list:
        violations = []
        for column in self.config.columns:
            catalog = self._catalog(column)
            values = catalog if catalog is not None else self.params.get("valores") or []
            allowed = {self._key(v) for v in values}
            shown = ", ".join(str(v) for v in values[:10]) + (" ..." if len(values) > 10 else "")
            where = "en el catálogo" if catalog is not None else "en la lista permitida"
            for row, value in self.filled_cells(data, column):
                if self._key(value) not in allowed:
                    violations.append(
                        self.violation(
                            row, column, value, f"'{value}' no está {where}", f"Use uno de: {shown}"
                        )
                    )
        return violations
