# Lectura de los encabezados de un Excel de ejemplo (HU-09) para armar o
# actualizar el borrador de una estructura. Los nombres se toman tal como
# vienen en el archivo; el tipo, el rol y la obligatoriedad los define el
# administrador al editar cada columna.

import unicodedata
from dataclasses import dataclass, field
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from apps.structures.models import DataType

from .powerbi_names import default_column_name

MAX_NAME = 150
COMPLIANCE_SUFFIX = "c/nc"


class HeaderReadError(Exception):
    pass


@dataclass
class SheetHeaders:
    sheet_name: str
    sheets: list[str]
    names: list[str]
    warnings: list[str] = field(default_factory=list)


def normalize(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(plain.casefold().replace(".", " ").split())


def read_headers(file, sheet_name: str | None, header_row: int) -> SheetHeaders:
    try:
        workbook = load_workbook(file, read_only=True, data_only=True)
    except (InvalidFileException, BadZipFile, OSError, KeyError, ValueError) as error:
        raise HeaderReadError("No se pudo abrir el archivo. Use un Excel .xlsx o .xlsm.") from error
    try:
        sheets = workbook.sheetnames
        if sheet_name and sheet_name not in sheets:
            raise HeaderReadError(f"El archivo no tiene la hoja «{sheet_name}». Hojas: {', '.join(sheets)}.")
        sheet = workbook[sheet_name] if sheet_name else workbook[sheets[0]]
        rows = sheet.iter_rows(min_row=header_row, max_row=header_row, values_only=True)
        header = list(next(rows, None) or ())
    finally:
        workbook.close()
    return build_headers(sheet.title, sheets, header_row, header)


def build_headers(title: str, sheets: list[str], header_row: int, header: list) -> SheetHeaders:
    """Nombres de columna exactos: solo se quitan los espacios del inicio y del final."""
    cells = ["" if cell is None else str(cell) for cell in header]
    while cells and not cells[-1].strip():
        cells.pop()
    result = SheetHeaders(sheet_name=title, sheets=sheets, names=[])
    seen: set[str] = set()
    blanks = 0
    for cell in cells:
        name = cell.strip()
        if not name:
            blanks += 1
            continue
        if name != cell:
            result.warnings.append(
                f"La columna «{name}» tenía espacios al inicio o al final en el Excel; se guardó sin ellos."
            )
        if len(name) > MAX_NAME:
            raise HeaderReadError(f"La columna «{name[:40]}…» supera los {MAX_NAME} caracteres.")
        if name.casefold() in seen:
            result.warnings.append(f"La columna «{name}» aparece repetida; se tomó solo la primera.")
            continue
        seen.add(name.casefold())
        result.names.append(name)
    if blanks:
        result.warnings.append(f"Se omitieron {blanks} celdas vacías del encabezado.")
    if not result.names:
        raise HeaderReadError(
            f"La fila {header_row} de la hoja «{title}» no tiene nombres de columnas. "
            "Revise la fila de encabezados."
        )
    return result


def detected_columns(headers: SheetHeaders) -> list[dict]:
    """Columnas nuevas sin tipo, rol ni obligatoriedad: se completan al editar el borrador."""
    return [
        {"name": name, "data_type": DataType.TEXT, "role": None, "required": False} for name in headers.names
    ]


def _stem(key: str) -> str:
    """Clave sin símbolos al inicio, para que «% Sal» y «Sal C/NC» se reconozcan."""
    return key.lstrip("%#°/ .-")


def pair_results(columns: list[dict]) -> dict[str, str | None]:
    """Columna de resultado de cada columna C/NC; None si no se encuentra una sola segura.

    Primero se une «X» con «X C/NC». Si no existe, se busca una columna que empiece con «X» y siga con
    la unidad, como «AFLATOXINA (ppb)» o «Coliformes totales UFC/g». Los nombres más largos se unen
    primero, para que «Mesófilos aerobios C/NC» no tome la columna de «Mesófilos aerobios Esterilidad
    Comercial». Si quedan dos posibles, no se une ninguna.
    """
    keys = {c["name"]: _stem(normalize(c["name"])) for c in columns}
    compliance = {
        name: key[: -len(COMPLIANCE_SUFFIX)].strip()
        for name, key in keys.items()
        if key.endswith(COMPLIANCE_SUFFIX) and "dictamen" not in key
    }
    free = {name: key for name, key in keys.items() if not key.endswith(COMPLIANCE_SUFFIX)}
    pairs: dict[str, str | None] = dict.fromkeys(compliance)
    for name, base in compliance.items():
        exact = next((result for result, key in free.items() if key == base), None)
        if exact:
            pairs[name] = exact
            del free[exact]
    for name, base in sorted(compliance.items(), key=lambda item: -len(item[1])):
        if pairs[name] or not base:
            continue
        options = [result for result, key in free.items() if key.startswith(base + " ")]
        if len(options) == 1:
            pairs[name] = options[0]
            del free[options[0]]
    return pairs


def detected_analyses(columns: list[dict], existing: set[str]) -> list[dict]:
    """Análisis que se deducen de pares resultado y C/NC que aún no existen en la categoría."""
    analyses = []
    for compliance, result in pair_results(columns).items():
        name = compliance[: -len(COMPLIANCE_SUFFIX)].strip()
        if name and name.casefold() not in existing:
            analyses.append({"name": name[:100], "result_column": result, "compliance_column": compliance})
    return analyses


def results_to_complete(columns: list[dict], analyses: list) -> list[dict]:
    """Análisis ya creados sin columna de resultado a los que ahora se les encontró una."""
    pairs = {name.casefold(): result for name, result in pair_results(columns).items() if result}
    found = []
    for analysis in analyses:
        result = pairs.get((analysis.compliance_column or "").casefold())
        if result and not analysis.result_column:
            found.append({"id": analysis.pk, "name": analysis.name, "result_column": result})
    return found


def compare_with_columns(existing: list, detected: list[dict]) -> dict:
    """Qué columnas del borrador se mantienen, cuáles son nuevas y cuáles ya no vienen en el archivo."""
    current = {c.name.casefold() for c in existing}
    file_keys = {d["name"].casefold() for d in detected}
    return {
        "kept": [d["name"] for d in detected if d["name"].casefold() in current],
        "new": [d["name"] for d in detected if d["name"].casefold() not in current],
        "removed": [c.name for c in existing if c.name.casefold() not in file_keys],
    }


def merge_columns(existing: list, detected: list[dict], sql_fields: dict | None = None) -> list[dict]:
    """Columnas finales en el orden del archivo; las que ya existían conservan su configuración.

    sql_fields trae el campo de la tabla SQL de julio de cada columna: ese es su nombre en Power BI.
    """
    current = {c.name.casefold(): c for c in existing}
    sql_fields = sql_fields or {}
    merged = []
    for item in detected:
        source = current.get(item["name"].casefold())
        if source is not None:
            fields = {"data_type": source.data_type, "role": source.role, "required": source.required}
            saved = source.powerbi_name
        else:
            fields = {"data_type": item["data_type"], "role": item["role"], "required": item["required"]}
            saved = None
        fields["powerbi_name"] = sql_fields.get(item["name"]) or saved or default_column_name(item["name"])
        merged.append({"name": item["name"], **fields})
    return merged
