from dataclasses import replace
from datetime import date
from io import BytesIO

from openpyxl import load_workbook

from app.domain.rules import registry
from app.domain.validation import ValidationEngine
from app.repositories.interfaces import LoadInfo
from app.services.excel_reader import ExcelReader
from app.services.load_processor import LoadProcessor
from tests.factories import HEADERS, VALID_ROW, excel_bytes, mycotoxin_config, quality_index_config
from tests.fakes import FakeUnitOfWork, MemoryStore

MAY = (date(2024, 5, 1), date(2024, 5, 31))
JUNE = (date(2024, 6, 1), date(2024, 6, 30))


def row(day="03/05/2024", plant="ABA Puembo", **changes):
    values = dict(zip(HEADERS, VALID_ROW, strict=True)) | {
        "F. INGRESO muestreo / solicitud": day,
        "PLANTA": plant,
    }
    return list((values | changes).values())


def load(load_id=10, period=MAY, plant="ABA Puembo"):
    return LoadInfo(load_id, 22, 4, 1, 7, plant, *period)


def run(rows, headers=HEADERS, loads=None, prepare=None):
    config = replace(mycotoxin_config(), catalogs={"PLANTA": ["ABA Puembo", "Congelados Pifo"]})
    store = MemoryStore(config, excel_bytes(rows, headers))
    store.loads = {item.load_id: item for item in loads or [load()]}
    if prepare:
        prepare(store)
    processor = LoadProcessor(lambda: FakeUnitOfWork(store), ExcelReader(), ValidationEngine(registry))
    processor.process(processor.claim(1))
    return store


def test_guarda_las_filas_validas_y_reemplaza_las_fechas_de_la_carga():
    store = run([row(), row()])
    result = store.result[10]
    assert (result.status, result.is_current, result.replaced_load_id) == ("VALIDADA", True, 5)
    assert (result.total_rows, result.valid_rows, result.rejected_rows) == (2, 2, 0)
    assert store.replaced == [(10, *MAY)]
    assert len(store.rows) == 2 and len(store.records) == 4
    assert result.error_file_id is None
    assert store.audit == [("procesar_carga", "VALIDADA: 2 de 2 filas guardadas")]


def test_fila_con_error_no_se_guarda_en_depurado_y_va_al_archivo_de_errores():
    store = run([row(), row(plant="", **{"AFLATOXINA C/NC": "talvez"})])
    result = store.result[10]
    assert result.status == "CON_ERRORES" and result.is_current
    assert (result.valid_rows, result.rejected_rows) == (1, 1)
    assert {r.row for r in store.records} == {2}
    assert [(r.number, r.is_valid) for r in store.rows] == [(2, True), (3, False)]
    sheet = load_workbook(BytesIO(store.files[result.error_file_id][1])).active
    assert {sheet.cell(r, 2).value for r in range(2, sheet.max_row + 1)} == {"PLANTA", "AFLATOXINA C/NC"}


def test_solo_ejecuta_la_planta_y_las_fechas_de_cada_carga():
    rows = [row(), row(day="05/06/2024"), row(day="01/01/2024"), row(plant="Congelados Pifo")]
    store = run(rows, loads=[load(10), load(11, JUNE)])
    assert {key: value.total_rows for key, value in store.result.items()} == {10: 1, 11: 1}
    assert [r.number for r in store.rows] == [2, 3]


def test_rango_sin_datos_no_se_ejecuta_pero_el_otro_si():
    store = run([row()], loads=[load(10), load(11, JUNE)])
    assert store.status[10][0] == "VALIDADA"
    assert store.status[11] == ("NO_EJECUTADA", "No hay datos en estas fechas.")


def test_historico_toma_el_periodo_de_sus_filas_validas():
    rows = [row(day="10/02/2019"), row(day="05/06/2024"), row(day="05/06/2099")]
    store = run(rows, loads=[load(period=(None, None))])
    result = store.result[10]
    assert (result.period_start, result.period_end) == (date(2019, 2, 10), date(2024, 6, 5))
    assert result.rejected_rows == 1 and "2099" in store.violations[0].reason


def test_planta_mal_escrita_es_error_aunque_no_haya_regla():
    store = run([row(), row(plant="ABA Puenbo")])
    assert [(v.row, v.column, v.correction) for v in store.violations] == [
        (3, "PLANTA", "Escriba ABA Puembo")
    ]


def test_si_todas_las_filas_tienen_error_no_reemplaza_lo_anterior():
    store = run([row(**{"AFLATOXINA C/NC": "talvez"})])
    result = store.result[10]
    assert result.status == "NO_EJECUTADA" and not result.is_current
    assert store.replaced == [] and store.rows == [] and store.records == []
    assert result.error_file_id and store.violations


def test_estructura_distinta_no_se_ejecuta():
    headers = [h if h != "PLANTA" else "SEDE" for h in HEADERS]
    store = run([row()], headers)
    assert store.status[10][0] == "NO_EJECUTADA"
    assert "Falta la columna PLANTA" in store.status[10][1]
    assert store.records == [] and store.rows == []


def test_guarda_las_columnas_de_la_estructura_tal_como_llegaron():
    headers = [{"PLANTA": "planta ", "LÍNEA": "Comentario"}.get(h, h) for h in HEADERS]
    store = run([row(**{"FUMONISINA C/NC": "N/A", "FUMONISINA (ppm)": None})], headers)
    data = store.rows[0].data
    assert data["PLANTA"] == "ABA Puembo" and data["FUMONISINA C/NC"] == "N/A"
    assert "Comentario" not in data and "LÍNEA" not in data


def test_un_fallo_revierte_esa_carga_y_no_muestra_detalles_internos():
    def fail(store):
        store.fail_on_clean = True

    store = run([row()], prepare=fail)
    assert store.status[10][0] == "FALLIDA"
    assert "simulado" not in store.status[10][1]
    assert store.rows == [] and store.records == [] and store.replaced == []


def test_informa_el_avance():
    store = run([row(), row(day="05/06/2024")], loads=[load(10), load(11, JUNE)])
    assert [percent for ids, percent in store.progress if 11 in ids] == [5, 60, 80]


def test_carga_los_indices_de_varias_plantas_de_un_mismo_excel():
    config = replace(quality_index_config(), catalogs={"PLANTA": ["ABA Puembo", "Congelados Pifo"]})
    rows = [
        ["03/05/2024", 18, "ABA Puembo", "Mascotas", 0.95, None, 0.9],
        ["03/05/2024", 18, "Congelados Pifo", "Congelados", 0.8, None, "alto"],
    ]
    store = MemoryStore(config, excel_bytes(rows, [c.name for c in config.columns]))
    loads = [load(), load(11, plant="Congelados Pifo"), load(12, plant="Huevos Tambillo")]
    store.loads = {item.load_id: item for item in loads}
    processor = LoadProcessor(lambda: FakeUnitOfWork(store), ExcelReader(), ValidationEngine(registry))
    processor.process(processor.claim(1))
    assert [store.status[key][0] for key in (10, 11, 12)] == ["VALIDADA", "NO_EJECUTADA", "NO_EJECUTADA"]
    assert [(r.row, r.column, r.value) for r in store.records] == [
        (2, "API HSD", 0.95),
        (2, "ICO proceso", 0.9),
    ]
    # Solo se retiran los datos anteriores de la planta que trajo filas válidas.
    assert store.replaced == [(10, *MAY)]
