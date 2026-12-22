from fastapi.testclient import TestClient
from main import app

from app.dependencies import get_processor


class SpyProcessor:
    def __init__(self):
        self.calls = []

    def process(self, load_id):
        self.calls.append(load_id)


def test_procesar_responde_202_y_procesa_en_segundo_plano():
    spy = SpyProcessor()
    app.dependency_overrides[get_processor] = lambda: spy
    try:
        response = TestClient(app).post("/cargas/15/procesar")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 202
    assert response.json() == {"carga_id": 15, "estado": "PROCESANDO"}
    assert spy.calls == [15]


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
