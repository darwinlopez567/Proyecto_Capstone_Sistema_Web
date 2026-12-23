# Datos de la categoría que algunas reglas necesitan además de su configuración.

from dataclasses import dataclass, field

from app.domain.models import AnalysisSpec


@dataclass(frozen=True)
class RuleContext:
    analyses: list[AnalysisSpec] = field(default_factory=list)
    # Columnas por rol (PRODUCTO_CODIGO, FECHA_MUESTREO, ...).
    roles: dict[str, str] = field(default_factory=dict)
    # Valores activos de los catálogos por rol (NEGOCIO, PLANTA, LINEA, CLASE_MUESTRA).
    catalogs: dict[str, list[str]] = field(default_factory=dict)
