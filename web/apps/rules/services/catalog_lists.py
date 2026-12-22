# Valores de los catálogos que usa la regla de lista permitida en las columnas con
# rol de negocio, planta, línea o clase de muestra (los mismos que lee el ELT).

from apps.structures.models import ColumnRole
from core.models import Business, Line, Plant, SampleClass

CATALOG_ROLES = {
    ColumnRole.BUSINESS: ("Negocios", Business),
    ColumnRole.PLANT: ("Plantas", Plant),
    ColumnRole.LINE: ("Líneas", Line),
    ColumnRole.SAMPLE_CLASS: ("Clases de muestra", SampleClass),
}


def catalog_columns(columns) -> dict[str, dict]:
    """Columna → nombre del catálogo y sus valores activos, solo para las columnas con rol de catálogo."""
    found = {}
    for column in columns:
        if column.role in CATALOG_ROLES:
            label, model = CATALOG_ROLES[column.role]
            values = list(
                model.objects.filter(is_active=True).order_by("name").values_list("name", flat=True)
            )
            found[column.name] = {"label": label, "values": values}
    return found
