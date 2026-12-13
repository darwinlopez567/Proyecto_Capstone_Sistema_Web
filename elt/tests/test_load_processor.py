from io import BytesIO

from openpyxl import load_workbook

from app.domain.rules import registry
from app.domain.validation import ValidationEngine
from app.services.excel_reader import ExcelReader
from app.services.load_processor import LoadProcessor
from tests.factories import HEADERS, VALID_ROW, excel_bytes, mycotoxin_config
from tests.fakes import FakeUnitOfWork, MemoryStore


def run(rows, headers=HEADERS):
    store = MemoryStore(mycotoxin_config(), excel_bytes(rows, headers))
    processor = LoadProcessor(lambda: FakeUnitOfWork(store), ExcelReader(), ValidationEngine(registry))
    return processor.process(10), store


def test_archivo_valido_queda_validado_y_pasa_a_depurado():
    result, store = run([VALID_ROW, VALID_ROW])
    assert result.status == "VALIDADA"
    assert (result.total_rows, result.valid_rows, result.rejected_rows) == (2, 2, 0)
    assert len(store.rows) == 2 and len(store.records) == 4
    assert result.error_file_id is None
    assert store.audit == [("procesar_carga", "VALIDADA")]


def test_fila_con_error_se_rechaza_y_se_genera_archivo_de_errores():
    bad = VALID_ROW.copy()
    bad[2] = ""          # PLANTA obligatoria
    bad[5] = "talvez"    # cumplimiento inválido
    result, store = run([VALID_ROW, bad])
    assert result.status == "CON_ERRORES"
    assert result.valid_rows + result.rejected_rows == result.total_rows
    assert {r.row for r in store.records} == {2}
    assert store.valid_rows == {2}
    sheet = load_workbook(BytesIO(store.files[result.error_file_id][1])).active
    assert sheet["A1"].value == "Fila"
    assert {sheet.cell(r, 2).value for r in range(2, sheet.max_row + 1)} == {"PLANTA", "AFLATOXINA C/NC"}


def test_estructura_distinta_no_se_ejecuta_pero_conserva_el_crudo():
    headers = [h for h in HEADERS if h != "FUMONISINA C/NC"]
    result, store = run([VALID_ROW[:7] + ["C"]], headers)
    assert result.status == "NO_EJECUTADA"
    assert "FUMONISINA C/NC" in result.message
    assert store.records == [] and len(store.rows) == 1


def test_un_fallo_revierte_todo_y_marca_la_carga_como_fallida():
    store = MemoryStore(mycotoxin_config(), excel_bytes([VALID_ROW]))
    store.fail_on_clean = True
    processor = LoadProcessor(lambda: FakeUnitOfWork(store), ExcelReader(), ValidationEngine(registry))
    result = processor.process(10)
    assert result.status == "FALLIDA"
    assert store.rows == [] and store.records == []
    assert store.status[10][0] == "FALLIDA"
    assert store.files[1][0] == "Micotoxinas.xlsx"
