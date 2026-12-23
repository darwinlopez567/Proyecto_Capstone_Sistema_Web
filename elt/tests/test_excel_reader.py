from io import BytesIO

import pytest
from openpyxl import Workbook

from app.domain.rules import ROW_NUMBER
from app.services.excel_reader import ExcelReader, ExcelReadError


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


def excel_with(headers, *rows) -> bytes:
    workbook = Workbook()
    for row in (headers, *rows):
        workbook.active.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_distingue_columnas_repetidas_y_sin_nombre():
    data = ExcelReader().read(excel_with(["ID", "ID", None, None], ["M-1", "M-2", "x", None]))
    assert [c for c in data.columns if c != ROW_NUMBER] == ["ID", "ID (repetida 2)", "Sin nombre (C)"]


def test_conserva_el_texto_no_aplica():
    data = ExcelReader().read(excel_with(["ID", "C/NC"], ["M-1", "N/A"]))
    assert data.loc[0, "C/NC"] == "N/A"


def test_hoja_unica_con_otro_nombre_se_lee_igual():
    data = ExcelReader().read(excel_with(["ID"], ["M-1"]), sheet_name="Micotoxinas")
    assert len(data) == 1


def test_archivo_que_no_es_excel():
    with pytest.raises(ExcelReadError):
        ExcelReader().read(b"no es un excel")
