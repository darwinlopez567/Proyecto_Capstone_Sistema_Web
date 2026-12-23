from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient
from main import app

from app.dependencies import get_file_checker
from app.repositories.interfaces import LoadInfo
from app.services.excel_reader import ExcelReader
from app.services.file_checker import FileChecker, PendingFileNotFoundError
from tests.factories import HEADERS, VALID_ROW, excel_bytes, mycotoxin_config
from tests.fakes import FakeUnitOfWork, MemoryStore

MAY = (date(2024, 5, 1), date(2024, 5, 31))
PLANTS = {"PLANTA": ["ABA Puembo", "ABA Durán", "Congelados Pifo"]}


def row(plant="ABA Puembo", day="03/05/2024", sample="MT-1"):
    return [sample, day, plant, *VALID_ROW[3:]]


def load(load_id=10, plant="ABA Puembo", period=MAY):
    return LoadInfo(load_id, 22, 4, 1, 7, plant, *period)


def checker(rows, headers=HEADERS, loads=None, content=None, config=None):
    config = config or replace(mycotoxin_config(), catalogs=PLANTS)
    store = MemoryStore(config, content or excel_bytes(rows, headers))
    store.loads = {item.load_id: item for item in loads or [load()]}
    return FileChecker(lambda: FakeUnitOfWork(store), ExcelReader())


def check(rows, **kwargs):
    return checker(rows, **kwargs).check(1)


def titles(notices):
    return [notice.title for notice in notices]


def test_cuenta_las_filas_y_muestra_solo_las_que_se_cargaran():
    result = check([row(), row(day="10/06/2024"), row(plant="ABA Durán"), row(sample="MT-4")])
    assert result.can_run
    assert (result.total_rows, result.selected_rows) == (4, 2)
    assert (result.out_of_range_rows, result.other_plant_rows) == (1, 1)
    assert [item.number for item in result.preview] == [2, 5]
    assert result.preview_columns == HEADERS
    assert titles(result.warnings) == ["El Excel trae filas de otras plantas"]


def test_falta_una_columna_obligatoria_y_sugiere_la_parecida():
    headers = ["PLANTAS" if h == "PLANTA" else h for h in HEADERS]
    result = check([row()], headers=headers)
    assert not result.can_run and result.preview == []
    assert titles(result.errors) == ["Falta la columna PLANTA"]
    assert "«PLANTAS»" in result.errors[0].detail


def test_columnas_opcionales_ausentes_mal_escritas_y_ajenas_solo_avisan():
    names = {"AFLATOXINA C/NC": "AFLATOXNA C/NC", "LÍNEA": "Comentario"}
    result = check([row()], headers=[names.get(h, h) for h in HEADERS])
    assert result.can_run
    similar, absent, extra = result.warnings
    assert similar.items == ["«AFLATOXNA C/NC» debería llamarse «AFLATOXINA C/NC»"]
    assert absent.items == ["LÍNEA"]
    assert extra.items == ["Comentario"]


def test_archivo_de_otra_planta_no_se_ejecuta():
    result = check([row(plant="ABA Durán"), row(plant="ABA Durán")])
    assert titles(result.errors) == ["El archivo no es de ABA Puembo"]
    assert result.errors[0].items == ["ABA Durán (2 filas)"]


def test_sin_datos_en_las_fechas_indica_las_del_archivo():
    result = check([row(day="10/06/2024"), row(day="12/06/2024")])
    assert titles(result.errors) == ["No hay datos en las fechas elegidas"]
    assert "10/06/2024 al 12/06/2024" in result.errors[0].detail


def test_planta_o_fecha_mal_escrita_se_incluye_para_marcarla_como_error():
    result = check([row(), row(plant="ABA Puenbo"), row(day="31/02/2024"), row(plant=None)])
    assert result.selected_rows == 4
    assert [item.number for item in result.preview if item.review] == [3, 4, 5]
    assert "3 filas" in result.warnings[0].title and "3, 4, 5" in result.warnings[0].detail


def test_reparte_por_planta_y_rango_y_avisa_lo_que_no_tiene_datos():
    june = (date(2024, 6, 1), date(2024, 6, 30))
    loads = [load(10), load(11, period=june), load(12, "Congelados Pifo"), load(13, "Congelados Pifo", june)]
    rows = [row(), row(day="05/06/2024"), row(plant="CONGELADOS PIFO "), row(plant="Congelados Pif")]
    result = check(rows, loads=loads)
    assert {item.load_id: item.rows for item in result.loads} == {10: 1, 11: 1, 12: 2, 13: 0}
    assert result.warnings[0].items == ["Congelados Pifo, 01/06/2024 al 30/06/2024"]


def test_historico_toma_todas_las_fechas_e_ignora_filas_de_plantilla():
    rows = [row(day="10/06/2019"), row(), [None, None, None, None, None, None, None, None, "C"]]
    result = check(rows, loads=[load(period=(None, None))])
    assert (result.total_rows, result.selected_rows) == (2, 2)
    assert result.first_date == date(2019, 6, 10)


def test_archivo_danado_sin_filas_o_sin_encabezado():
    assert titles(check([], content=b"no es un excel").errors) == ["No se pudo leer el archivo"]
    assert titles(check([]).errors) == ["El archivo no tiene filas"]
    assert "nombres de columnas" in check([], headers=[]).errors[0].detail


def test_estructura_sin_columna_de_planta_definida():
    config = mycotoxin_config()
    columns = [replace(c, role=None) if c.role == "PLANTA" else c for c in config.columns]
    config = replace(config, columns=columns)
    result = check([row()], config=config)
    assert result.errors[0].items == ["Planta"]


def test_archivo_sin_cargas_pendientes():
    with pytest.raises(PendingFileNotFoundError):
        checker([row()]).check(99)


def test_ruta_de_verificacion():
    app.dependency_overrides[get_file_checker] = lambda: checker([row()])
    try:
        client = TestClient(app)
        response, missing = client.get("/archivos/1/verificacion"), client.get("/archivos/99/verificacion")
    finally:
        app.dependency_overrides.clear()
    body = response.json()
    assert body["puede_ejecutar"] is True and body["filas_a_cargar"] == 1
    assert body["cargas"][0]["inicio"] == "2024-05-01"
    assert body["vista_previa"]["filas"][0]["numero"] == 2
    assert missing.status_code == 404


def test_avisa_las_plantas_que_no_vienen_y_carga_las_demas():
    loads = [load(), load(11, "ABA Durán"), load(12, "Congelados Pifo")]
    result = check([row(), row(plant="ABA Durán", day="10/06/2024")], loads=loads)
    assert result.can_run and result.selected_rows == 1
    notices = {notice.title: notice.items for notice in result.warnings}
    assert notices == {
        "Hay plantas que no vienen en el Excel": ["Congelados Pifo"],
        "Una parte de la carga no tiene datos": ["ABA Durán, 01/05/2024 al 31/05/2024"],
    }
