# «Descargar combinado» (HU-25): un Excel con los datos vigentes de todas las plantas de una categoría.

import json
import tempfile
from datetime import date, datetime
from math import isfinite
from typing import BinaryIO

from apps.history.repositories import CombinedRepository
from apps.structures.models import DataType
from core.infrastructure import MAX_ROWS, write_xlsx
from core.interfaces import AuditEntry, AuditLogger
from core.models import Category
from core.modules import Module

IN_MEMORY = 20 * 1024 * 1024


class CombinedNotAvailableError(Exception):
    """No se puede armar el Excel; el mensaje se muestra al usuario."""


def cell_value(text: str | None, data_type: str) -> str | float | datetime | None:
    """Devuelve números y fechas como tales; lo que no se reconoce queda como llegó."""
    if text is None:
        return None
    try:
        if data_type == DataType.NUMBER:
            number = float(text.replace(",", "."))
            return number if isfinite(number) else text
        if data_type == DataType.DATE:
            return datetime.fromisoformat(text).replace(tzinfo=None)
    except ValueError:
        pass
    return text


class CombinedService:
    def __init__(self, rows: CombinedRepository, audit: AuditLogger):
        self.rows = rows
        self.audit = audit

    def build(self, category: Category, start: date | None, end: date | None, user) -> BinaryIO:
        """Arma el Excel en un archivo temporal; no se guarda en el sistema."""
        rows = self.rows.rows(category.pk, start, end)
        structure = self.rows.structure(category.pk)
        header_row = structure.header_row if structure else 1
        total = rows.count()
        if not total:
            raise CombinedNotAvailableError("No hay datos cargados de esta categoría en esas fechas.")
        if total + header_row > MAX_ROWS:
            raise CombinedNotAvailableError(
                f"Son {total} filas y un Excel admite {MAX_ROWS}. Elija un rango de fechas más corto."
            )
        columns = self.rows.columns(category.pk, structure)
        title = (structure and structure.sheet_name) or "Datos"
        file = tempfile.SpooledTemporaryFile(max_size=IN_MEMORY)  # noqa: SIM115
        write_xlsx(file, title, list(columns), self._values(rows, columns), header_row)
        file.seek(0)
        self._log(category, start, end, total, user)
        return file

    def _values(self, rows, columns: dict[str, str]):
        for text in self.rows.data(rows):
            data = json.loads(text)
            yield [cell_value(data.get(name), data_type) for name, data_type in columns.items()]

    def _log(self, category: Category, start: date | None, end: date | None, total: int, user) -> None:
        details = {"Categoría": category.name, "Filas": total}
        if start:
            details["Desde"] = f"{start:%d/%m/%Y}"
        if end:
            details["Hasta"] = f"{end:%d/%m/%Y}"
        self.audit.log(
            AuditEntry(
                user.pk,
                Module.HISTORY,
                "descargar_combinado",
                "categoria",
                str(category.pk),
                new_value=json.dumps(details, ensure_ascii=False),
            )
        )
