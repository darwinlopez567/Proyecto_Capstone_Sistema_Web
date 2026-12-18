# Datos de la categoría que algunas reglas necesitan además de su configuración.

from dataclasses import dataclass, field

from app.domain.limits import LimitTable
from app.domain.models import AnalysisSpec


@dataclass(frozen=True)
class RuleContext:
    analyses: list[AnalysisSpec] = field(default_factory=list)
    limits: LimitTable = field(default_factory=LimitTable)
    # Columnas por rol (PRODUCTO_CODIGO, FECHA_MUESTREO, ...).
    roles: dict[str, str] = field(default_factory=dict)
