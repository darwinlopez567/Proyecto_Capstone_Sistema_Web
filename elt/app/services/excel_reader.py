# Extracción: lee el Excel tal como llegó (la "E" de ELT).

import re
import zipfile
from datetime import date, datetime
from io import BytesIO
from posixpath import join, normpath
from xml.etree import ElementTree

import pandas as pd
from openpyxl.utils import coordinate_to_tuple, get_column_letter
from python_calamine import CalamineError, CalamineWorkbook

from app.domain.rules.base import ROW_NUMBER

CHUNK = 4 * 1024 * 1024
ERROR_CELL = re.compile(rb'<c\s(?=[^>]*\bt="e")[^>]*?\br="([A-Z]+\d+)"[^>]*>.*?<v>([^<]*)</v>', re.S)
RELATION_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


class ExcelReadError(ValueError):
    """El archivo no se puede leer; el mensaje se muestra al usuario."""


class ExcelReader:
    def read(self, content: bytes, sheet_name: str | None = None, header_row: int = 1) -> pd.DataFrame:
        """Devuelve las filas del archivo con el número de fila del Excel en ROW_NUMBER."""
        sheet, rows = self._rows(content, sheet_name)
        if len(rows) < header_row or not any(_header_text(cell) for cell in rows[header_row - 1]):
            raise ExcelReadError(f"La fila {header_row} de la hoja «{sheet}» no tiene nombres de columnas.")
        errors = _error_cells(content, sheet)
        for (row, column), text in errors.items():
            if row <= len(rows) and column <= len(rows[row - 1]):
                rows[row - 1][column - 1] = text

        names = _column_names(rows[header_row - 1])
        body = [[_cell(value) for value in row] for row in rows[header_row:]]
        data = pd.DataFrame(body, columns=names, dtype=object)
        data[ROW_NUMBER] = range(header_row + 1, header_row + 1 + len(body))
        unnamed = [name for name in names if name.startswith("Sin nombre (") and data[name].isna().all()]
        data = data.drop(columns=unnamed)
        data = data.dropna(how="all", subset=[c for c in data.columns if c != ROW_NUMBER])
        return data.reset_index(drop=True)

    def _rows(self, content: bytes, sheet_name: str | None) -> tuple[str, list[list]]:
        try:
            workbook = CalamineWorkbook.from_filelike(BytesIO(content))
            sheets = workbook.sheet_names
            sheet = sheet_name or sheets[0]
            if sheet not in sheets:
                # Si el libro trae una sola hoja se lee esa, aunque tenga otro nombre.
                if len(sheets) > 1:
                    raise ExcelReadError(
                        f"El archivo no tiene la hoja «{sheet}». Hojas del archivo: {', '.join(sheets)}."
                    )
                sheet = sheets[0]
            return sheet, workbook.get_sheet_by_name(sheet).to_python(skip_empty_area=False)
        except (CalamineError, zipfile.BadZipFile, IndexError) as error:
            raise ExcelReadError("No se pudo abrir el Excel: el archivo está dañado o protegido.") from error


def _header_text(value) -> str:
    return str(_cell(value) if _cell(value) is not None else "").strip()


def _column_names(header: list) -> list[str]:
    """Nombres únicos: las columnas repetidas o sin nombre se distinguen para poder avisar."""
    names: list[str] = []
    seen: dict[str, int] = {}
    for position, cell in enumerate(header, start=1):
        name = _header_text(cell) or f"Sin nombre ({get_column_letter(position)})"
        seen[name] = seen.get(name, 0) + 1
        names.append(name if seen[name] == 1 else f"{name} (repetida {seen[name]})")
    return names


def _cell(value):
    if value == "":
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, date) and not isinstance(value, datetime):
        return datetime(value.year, value.month, value.day)
    return value


def _sheet_path(package: zipfile.ZipFile, sheet: str) -> str | None:
    """Ruta del XML de la hoja dentro del archivo de Excel."""
    book = ElementTree.fromstring(package.read("xl/workbook.xml"))
    relation = next(
        (s.get(RELATION_ID) for s in book.iter() if s.tag.endswith("}sheet") and s.get("name") == sheet), None
    )
    links = ElementTree.fromstring(package.read("xl/_rels/workbook.xml.rels"))
    target = next((link.get("Target") for link in links if link.get("Id") == relation), None)
    if target is None:
        return None
    return target.lstrip("/") if target.startswith("/") else normpath(join("xl", target))


def _error_cells(content: bytes, sheet: str) -> dict[tuple[int, int], str]:
    """Celdas con #N/A, #¡REF!, #¡DIV/0!, etc.: el lector las devuelve vacías y aquí se recuperan."""
    errors = {}
    with zipfile.ZipFile(BytesIO(content)) as package:
        path = _sheet_path(package, sheet)
        if path is None or path not in package.namelist():
            return errors
        with package.open(path) as part:
            pending = b""
            while chunk := part.read(CHUNK):
                pending += chunk
                # Se corta en el fin de una fila para no partir una celda.
                end = pending.rfind(b"</row>")
                if end == -1:
                    continue
                _collect(pending[:end], errors)
                pending = pending[end:]
            _collect(pending, errors)
    return errors


def _collect(xml: bytes, errors: dict) -> None:
    if b't="e"' not in xml:
        return
    for reference, text in ERROR_CELL.findall(xml):
        errors[coordinate_to_tuple(reference.decode())] = text.decode()
