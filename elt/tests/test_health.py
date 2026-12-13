from fastapi.testclient import TestClient

from main import app


def test_salud_responde_ok():
    response = TestClient(app).get("/salud")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "elt"}
