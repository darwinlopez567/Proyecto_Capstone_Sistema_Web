def test_salud_responde_ok(client):
    response = client.get("/salud/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
