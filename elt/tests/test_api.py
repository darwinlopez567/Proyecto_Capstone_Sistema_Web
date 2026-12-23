from fastapi.testclient import TestClient
from main import app

from app.dependencies import get_processor
from app.repositories.interfaces import LoadInfo


class SpyProcessor:
    def __init__(self, loads):
        self.loads, self.processed = loads, []

    def claim(self, file_id):
        return self.loads

    def process(self, loads):
        self.processed.append(loads)


def process(spy):
    app.dependency_overrides[get_processor] = lambda: spy
    try:
        return TestClient(app).post("/archivos/3/procesar")
    finally:
        app.dependency_overrides.clear()


def test_procesar_responde_202_y_ejecuta_en_segundo_plano():
    spy = SpyProcessor([LoadInfo(15, 1, 4, 3, 7)])
    response = process(spy)
    assert response.status_code == 202
    assert response.json() == {"archivo_id": 3, "cargas": [15]}
    assert spy.processed == [spy.loads]


def test_procesar_dos_veces_no_repite_la_ejecucion():
    spy = SpyProcessor([])
    assert process(spy).status_code == 409
    assert spy.processed == []


def test_lista_los_tipos_de_regla():
    response = TestClient(app).get("/reglas/tipos")
    assert response.status_code == 200
    assert "obligatorio" in response.json()


def test_catalogo_de_reglas_con_parametros():
    response = TestClient(app).get("/reglas/catalogo")
    by_code = {item["codigo"]: item for item in response.json()}
    assert by_code["coherencia_dictamen"]["etapa"] == "entre_columnas"
    assert "coherencia_cumplimiento" not in by_code
    assert by_code["rango"]["parametros"]["maximo"]
    assert len(by_code) == 13
