# Conexión de las columnas de la estructura con los campos de la tabla SQL de julio de su
# categoría (script «Script Base de Datos.sql»). El nombre del campo es el que usa la vista
# de Power BI, así el tablero existente encuentra cada dato.

import json
import re
import unicodedata
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "tablas_julio.json"

# Palabras que el Excel y el SQL escriben distinto pero dicen lo mismo.
SAME_WORD = {"n": "numero", "no": "numero", "nro": "numero", "f": "fecha", "%": "porcentaje"}
IGNORED = {"de", "del", "y"}


@cache
def july_tables() -> dict[str, list[str]]:
    return json.loads(DATA.read_text(encoding="utf-8"))


def field_key(text: str) -> str:
    """Clave para comparar un encabezado del Excel con un campo SQL: «N° CASO» y «Numero_Caso» son iguales."""
    plain = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().casefold()
    plain = re.sub(r"\(\s*\d+\s*\)", " ", plain)  # «Ausencia (1) /Presencia (2)»
    plain = re.sub(r"\(([^)]*)\)", lambda unit: unit.group(1).replace("/", ""), plain)  # «(g/cm3)» = «Gcm3»
    plain = plain.replace("%", " % ")
    words = re.split(r"[^a-z0-9%]+", plain)
    return " ".join(SAME_WORD.get(w, w) for w in words if w and w not in IGNORED)


def july_table(category) -> tuple[str, list[str]] | None:
    """Tabla de julio de la categoría: la de su vista de Power BI o la que empieza con su nombre.

    «Metales pesados» es «Metales_Pesados_y_Minerales» y «Físico-químico» es «Fisico_Quimico».
    """
    tables = july_tables()
    keys = {field_key(name): name for name in tables}
    view = field_key(category.powerbi_view or "")
    if view in keys:
        return keys[view], tables[keys[view]]
    wanted = field_key(category.name).split()
    found = [name for key, name in keys.items() if wanted and key.split()[: len(wanted)] == wanted]
    if len(found) == 1:
        return found[0], tables[found[0]]
    return None


def _without_percent(key: str) -> str:
    return " ".join(w for w in key.split() if w not in ("%", "porcentaje"))


def matching_field(column_name: str, fields: list[str]) -> str | None:
    """Campo SQL que corresponde al encabezado; None si no hay uno solo.

    Si no hay uno igual, se prueba sin el «%», porque «% Sal» en el SQL se llama «Sal».
    """
    key = field_key(column_name)
    for clean in (lambda text: text, _without_percent):
        found = [f for f in fields if clean(field_key(f)) == clean(key)]
        if len(found) == 1:
            return found[0]
        if found:
            return None
    return None


@dataclass
class SqlConnection:
    table: str
    fields: dict[str, str] = field(default_factory=dict)  # columna → campo SQL
    missing: list[str] = field(default_factory=list)  # columnas sin campo
    unused: list[str] = field(default_factory=list)  # campos sin columna

    @property
    def complete(self) -> bool:
        return not self.missing and not self.unused


def connect_columns(category, names: list[str], current: dict | None = None) -> SqlConnection | None:
    """Une cada columna con un campo de la tabla de julio de la categoría.

    current trae el nombre para Power BI ya guardado de cada columna: si es un campo de la
    tabla, se respeta. None si la categoría no tiene tabla en el script de julio.
    """
    table = july_table(category)
    if table is None:
        return None
    table_name, fields = table
    by_fold = {f.casefold(): f for f in fields}
    result = SqlConnection(table_name)
    taken = set()
    for name in names:
        chosen = by_fold.get(((current or {}).get(name) or "").casefold())
        if chosen is None:
            chosen = matching_field(name, fields)
        if chosen is None or chosen in taken:
            result.missing.append(name)
            continue
        taken.add(chosen)
        result.fields[name] = chosen
    result.unused = [f for f in fields if f not in taken]
    return result
