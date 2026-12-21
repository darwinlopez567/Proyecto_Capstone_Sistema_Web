from io import BytesIO

from openpyxl import Workbook

from app.domain.rules import ROW_NUMBER
from app.services.excel_reader import ExcelReader


def workbook_with_errors() -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["ID", "RESULTADO", "C/NC"])
    sheet.append(["M-1", 4, "C"])
    sheet.append([None, None, None])
    sheet.append(["M-2", "#DIV/0!", "#N/A"])
    for cell in sheet[4][1:]:
        cell.data_type = "e"
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_conserva_los_errores_de_formula_y_quita_filas_vacias():
    data = ExcelReader().read(workbook_with_errors())
    assert list(data[ROW_NUMBER]) == [2, 4]
    assert data.loc[1, "RESULTADO"] == "#DIV/0!"
    assert data.loc[1, "C/NC"] == "#N/A"
    assert data.loc[0, "RESULTADO"] == 4
