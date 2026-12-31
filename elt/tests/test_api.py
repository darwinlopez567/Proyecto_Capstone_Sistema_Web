from fastapi.testclient import TestClient
from main import app

from app.dependencies import get_processor, get_reprocessor
from app.repositories.interfaces import LoadInfo, ReprocessInfo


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


class SpyReprocessor:
    def __init__(self, info):
        self.info, self.calls = info, []

    def claim_comparison(self, reprocess_id):
        return self.info

    claim_application = claim_comparison

    def compare(self, info):
        self.calls.append("comparar")

    def apply(self, info):
        self.calls.append("aplicar")


def reprocess(spy) -> list[int]:
    app.dependency_overrides[get_reprocessor] = lambda: spy
    try:
        client = TestClient(app)
        return [client.post(f"/reprocesos/5/{step}").status_code for step in ("comparar", "aplicar")]
    finally:
        app.dependency_overrides.clear()


def test_reproceso_compara_y_aplica_en_segundo_plano():
    spy = SpyReprocessor(ReprocessInfo(5, 4, 2, 7))
    assert reprocess(spy) == [202, 202]
    assert spy.calls == ["comparar", "aplicar"]


def test_reproceso_que_no_esta_listo_no_se_ejecuta():
    spy = SpyReprocessor(None)
    assert reprocess(spy) == [409, 409]
    assert spy.calls == []
