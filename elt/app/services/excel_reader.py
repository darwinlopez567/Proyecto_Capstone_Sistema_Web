"""Extracción: lee el Excel tal como llegó (la "E" de ELT)."""

from io import BytesIO

import pandas as pd

from app.domain.rules.base import ROW_NUMBER


class ExcelReader:
    def read(self, content: bytes, sheet_name: str | None = None, header_row: int = 1) -> pd.DataFrame:
        """Devuelve las filas del archivo con el número de fila del Excel en ROW_NUMBER."""
        data = pd.read_excel(
            BytesIO(content),
            sheet_name=sheet_name if sheet_name else 0,
            header=header_row - 1,
            dtype=object,
            engine="openpyxl",
        )
        data = data.dropna(how="all")
        data.columns = [str(c) for c in data.columns]
        data[ROW_NUMBER] = data.index + header_row + 1
        return data.reset_index(drop=True)
