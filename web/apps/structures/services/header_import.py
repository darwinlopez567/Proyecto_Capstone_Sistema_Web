# Lectura de los encabezados de un Excel de ejemplo (HU-09) para armar o
# actualizar el borrador de una estructura: tipo y rol se deducen del nombre
# de la columna y, si el archivo trae datos, de los primeros valores.

import difflib
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from apps.structures.models import ColumnRole, DataType

SAMPLE_ROWS = 30
SIMILARITY = 0.75
COMPLIANCE_VALUES = {"c", "nc", "n/a", "na"}

# Roles que casi siempre son obligatorios en las plantillas de las plantas.
REQUIRED_ROLES = {
    ColumnRole.SAMPLE_ID,
    ColumnRole.SAMPLING_DATE,
    ColumnRole.BUSINESS,
    ColumnRole.PLANT,
    ColumnRole.LINE,
    ColumnRole.SAMPLE_CLASS,
    ColumnRole.FINAL_VERDICT,
}


class HeaderReadError(Exception):
    pass


@dataclass
class SheetHeaders:
    sheet_name: str
    sheets: list[str]
    names: list[str]
    samples: dict[str, list] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def normalize(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(plain.casefold().replace(".", " ").split())


def _clean(value) -> str:
    return " ".join(str(value).split()) if value is not None else ""


def read_headers(file, sheet_name: str | None, header_row: int) -> SheetHeaders:
    try:
        workbook = load_workbook(file, read_only=True, data_only=True)
    except (InvalidFileException, OSError, KeyError, ValueError) as error:
        raise HeaderReadError("No se pudo abrir el archivo. Use un Excel .xlsx o .xlsm.") from error
    try:
        sheets = workbook.sheetnames
        if sheet_name and sheet_name not in sheets:
            raise HeaderReadError(f"El archivo no tiene la hoja «{sheet_name}». Hojas: {', '.join(sheets)}.")
        sheet = workbook[sheet_name] if sheet_name else workbook[sheets[0]]
        rows = sheet.iter_rows(min_row=header_row, max_row=header_row + SAMPLE_ROWS, values_only=True)
        header = next(rows, None) or ()
        data = [row for row in rows if any(v not in (None, "") for v in row)]
    finally:
        workbook.close()
    return _build(sheet.title, sheets, header_row, list(header), data)


def _build(title: str, sheets: list[str], header_row: int, header: list, data: list) -> SheetHeaders:
    while header and _clean(header[-1]) == "":
        header.pop()
    result = SheetHeaders(sheet_name=title, sheets=sheets, names=[])
    seen: dict[str, str] = {}
    blanks = 0
    for index, cell in enumerate(header):
        name = _clean(cell)[:150]
        if not name:
            blanks += 1
            continue
        key = name.casefold()
        if key in seen:
            result.warnings.append(f"La columna «{name}» aparece repetida; se tomó solo la primera.")
            continue
        seen[key] = name
        result.names.append(name)
        values = (row[index] for row in data if index < len(row))
        result.samples[name] = [v for v in values if v not in (None, "")]
    if blanks:
        result.warnings.append(f"Se omitieron {blanks} celdas vacías del encabezado.")
    if not result.names:
        raise HeaderReadError(
            f"La fila {header_row} de la hoja «{title}» no tiene nombres de columnas. "
            "Revise la fila de encabezados."
        )
    return result


def _type_from_values(values: list) -> str | None:
    if not values:
        return None
    if all(isinstance(v, datetime | date) for v in values):
        return DataType.DATE
    if all(isinstance(v, int | float) and not isinstance(v, bool) for v in values):
        return DataType.NUMBER
    if all(isinstance(v, str) and v.strip().casefold() in COMPLIANCE_VALUES for v in values):
        return DataType.COMPLIANCE
    return None


def guess_type(name: str, values: list, result_names: set[str]) -> str:
    text = normalize(name)
    if text.endswith("c/nc") or "dictamen" in text:
        return DataType.COMPLIANCE
    if text.startswith("fecha") or text.startswith("f ") or " fecha" in text:
        return DataType.DATE
    if found := _type_from_values(values):
        return found
    if text in result_names or _looks_numeric(text):
        return DataType.NUMBER
    return DataType.TEXT


NUMBER_WORDS = {"indice", "costo", "costos", "usd", "cantidad", "total", "porcentaje", "promedio", "valor"}


def _looks_numeric(text: str) -> bool:
    words = set(text.replace("%", " % ").replace("$", " $ ").split())
    return bool(words & (NUMBER_WORDS | {"%", "$"}))


ROLE_RULES = [
    (ColumnRole.FINAL_VERDICT, lambda t: "dictamen" in t),
    (ColumnRole.SAMPLING_DATE, lambda t: "muestreo" in t),
    (ColumnRole.ANALYSIS_DATE, lambda t: "fecha" in t and "analisis" in t),
    (ColumnRole.SAMPLE_ID, lambda t: t == "id" or t.startswith("id ")),
    (ColumnRole.SAMPLE_CODE, lambda t: "codigo de muestra" in t or "caso" in t.split()),
    (ColumnRole.BUSINESS, lambda t: t == "negocio"),
    (ColumnRole.PLANT, lambda t: t == "planta"),
    (ColumnRole.LINE, lambda t: t == "linea"),
    (ColumnRole.PRODUCT_CODE, lambda t: "sap" in t.split() or t in ("codigo producto", "codigo del item")),
    (ColumnRole.PRODUCT_DESCRIPTION, lambda t: t in ("descripcion", "producto", "descripcion del producto")),
    (ColumnRole.SAMPLE_CLASS, lambda t: t.startswith("clase")),
    (ColumnRole.LOT, lambda t: t == "lote"),
]


def guess_role(name: str, taken: set[str]) -> str | None:
    text = normalize(name)
    for role, matches in ROLE_RULES:
        if role not in taken and matches(text):
            return role
    return None


def detected_columns(headers: SheetHeaders) -> list[dict]:
    """Columnas leídas con el tipo, rol y obligatoriedad sugeridos."""
    keys = {normalize(n) for n in headers.names}
    result_names = {k[: -len(" c/nc")] for k in keys if k.endswith(" c/nc")}
    columns, taken = [], set()
    for name in headers.names:
        data_type = guess_type(name, headers.samples.get(name, []), result_names)
        role = guess_role(name, taken)
        if role == ColumnRole.SAMPLING_DATE and data_type != DataType.DATE:
            role = None
        if role:
            taken.add(role)
        required = role in REQUIRED_ROLES
        columns.append({"name": name, "data_type": data_type, "role": role, "required": required})
    return columns


def similar_names(missing: list[str], new: list[str]) -> dict[str, str]:
    """Para cada columna que ya no viene, el nombre nuevo más parecido (posible cambio de nombre)."""
    pending = {normalize(n): n for n in new}
    matches = {}
    for name in missing:
        found = difflib.get_close_matches(normalize(name), list(pending), n=1, cutoff=SIMILARITY)
        if found:
            matches[name] = pending.pop(found[0])
    return matches


def detected_analyses(columns: list[dict], existing: set[str], skip: set[str] = frozenset()) -> list[dict]:
    """Análisis que se deducen de pares «X» y «X C/NC» que aún no existen en la categoría.
    Se omiten las columnas de skip (las que podrían ser un cambio de nombre)."""
    by_key = {normalize(c["name"]): c["name"] for c in columns}
    analyses = []
    for column in columns:
        if column["data_type"] != DataType.COMPLIANCE or column["role"] or column["name"] in skip:
            continue
        key = normalize(column["name"])
        if not key.endswith("c/nc"):
            continue
        base = key[: -len("c/nc")].strip()
        result = by_key.get(base)
        name = result or column["name"][: -len("C/NC")].strip()
        if name and name.casefold() not in existing:
            analyses.append(
                {"name": name[:100], "result_column": result, "compliance_column": column["name"]}
            )
    return analyses


def compare_with_columns(existing: list, detected: list[dict]) -> dict:
    """Qué columnas del borrador se mantienen, cuáles son nuevas y cuáles ya no vienen en el archivo."""
    current = {c.name.casefold(): c for c in existing}
    file_keys = {d["name"].casefold() for d in detected}
    new = [d["name"] for d in detected if d["name"].casefold() not in current]
    removed = [c.name for c in existing if c.name.casefold() not in file_keys]
    return {
        "kept": [d["name"] for d in detected if d["name"].casefold() in current],
        "new": new,
        "removed": removed,
        "suggestions": similar_names(removed, new),
    }


def merge_columns(existing: list, detected: list[dict], renames: dict[str, str]) -> list[dict]:
    """Columnas finales en el orden del archivo. Las que ya existían (o se renombraron)
    conservan su tipo, rol y obligatoriedad; las nuevas toman lo sugerido."""
    current = {c.name.casefold(): c for c in existing}
    renamed_from = {new.casefold(): current[old.casefold()] for old, new in renames.items()}
    merged, taken = [], set()
    for item in detected:
        key = item["name"].casefold()
        source = current.get(key) or renamed_from.get(key)
        if source is not None:
            fields = {"data_type": source.data_type, "role": source.role, "required": source.required}
            taken.add(source.role)
        else:
            fields = {"data_type": item["data_type"], "role": item["role"], "required": item["required"]}
        merged.append({"name": item["name"], **fields, "_kept": source is not None})
    for column in merged:
        if not column.pop("_kept") and column["role"]:
            if column["role"] in taken:
                column["role"], column["required"] = None, False
            taken.add(column["role"])
    return merged
