# Extracción: lee el Excel tal como llegó (la "E" de ELT).

from io import BytesIO

import pandas as pd
from openpyxl import load_workbook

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
        data.columns = [str(c) for c in data.columns]
        data[ROW_NUMBER] = data.index + header_row + 1
        self._keep_formula_errors(data, content, sheet_name, header_row)
        data = data.dropna(how="all", subset=[c for c in data.columns if c != ROW_NUMBER])
        return data.reset_index(drop=True)

    def _keep_formula_errors(self, data: pd.DataFrame, content: bytes, sheet_name, header_row: int) -> None:
        """pandas convierte #N/A, #¡REF!, etc. en celdas vacías; se devuelven a la tabla para validarlas."""
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
        sheet = workbook[sheet_name] if sheet_name else workbook.worksheets[0]
        rows = sheet.iter_rows(min_row=header_row + 1, max_col=len(data.columns) - 1)
        for index, cells in enumerate(rows):
            if index >= len(data):
                break
            for position, cell in enumerate(cells):
                if cell.data_type == "e":
                    data.iat[index, position] = cell.value
        workbook.close()
