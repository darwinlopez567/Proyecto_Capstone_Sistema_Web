from fastapi.testclient import TestClient

from app.dependencies import get_processor
from main import app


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
