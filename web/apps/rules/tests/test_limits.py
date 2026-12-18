import pytest

from apps.audit.models import AuditLog
from apps.rules.models import Limit, Product

pytestmark = pytest.mark.django_db


def test_limits_page_lists_analyses_without_limit(client, admin, category, analysis):
    client.force_login(admin)
    content = client.get(f"/reglas/{category.pk}/limites/").content.decode()
    assert "AFLATOXINA" in content
    assert "Sin límite registrado" in content


def test_create_general_and_product_limits(client, admin, category, analysis):
    client.force_login(admin)
    product = Product.objects.create(sap_code="1002345", description="Maíz amarillo")
    client.post(
        f"/reglas/{category.pk}/limites/nuevo/",
        {"analysis": analysis.pk, "kind": "numero", "maximum": "20", "unit": "ppb"},
    )
    client.post(
        f"/reglas/{category.pk}/limites/nuevo/",
        {"analysis": analysis.pk, "product": product.pk, "kind": "numero", "maximum": "30"},
    )
    limits = list(Limit.objects.order_by("id"))
    assert [format(x.maximum.normalize(), "f") for x in limits] == ["20", "30"]
    assert limits[0].valid_from.year == 2019
    assert limits[1].product == product
    content = client.get(f"/reglas/{category.pk}/limites/").content.decode()
    assert "máximo 20 ppb" in content
    assert AuditLog.objects.filter(action="crear_limite").count() == 2


def test_overlapping_limit_is_rejected(client, admin, category, analysis):
    client.force_login(admin)
    data = {"analysis": analysis.pk, "kind": "numero", "maximum": "20"}
    client.post(f"/reglas/{category.pk}/limites/nuevo/", data)
    response = client.post(f"/reglas/{category.pk}/limites/nuevo/", data)
    assert "Ya hay un límite para ese análisis" in response.content.decode()
    assert Limit.objects.count() == 1


def test_closed_limit_allows_a_new_one(client, admin, category, analysis):
    client.force_login(admin)
    client.post(
        f"/reglas/{category.pk}/limites/nuevo/",
        {"analysis": analysis.pk, "kind": "numero", "maximum": "10", "valid_to": "2023-12-31"},
    )
    client.post(
        f"/reglas/{category.pk}/limites/nuevo/",
        {"analysis": analysis.pk, "kind": "numero", "maximum": "20", "valid_from": "2024-01-01"},
    )
    assert Limit.objects.count() == 2


def test_text_limit_and_validation(client, admin, category, analysis):
    client.force_login(admin)
    response = client.post(
        f"/reglas/{category.pk}/limites/nuevo/", {"analysis": analysis.pk, "kind": "texto"}
    )
    assert "Escriba el valor esperado." in response.content.decode()
    response = client.post(
        f"/reglas/{category.pk}/limites/nuevo/",
        {"analysis": analysis.pk, "kind": "numero", "minimum": "5", "maximum": "1"},
    )
    assert "El mínimo no puede ser mayor que el máximo." in response.content.decode()
    client.post(
        f"/reglas/{category.pk}/limites/nuevo/",
        {"analysis": analysis.pk, "kind": "texto", "text": "Ausencia", "maximum": "3"},
    )
    limit = Limit.objects.get()
    assert limit.text == "Ausencia" and limit.maximum is None


def test_edit_and_delete_limit(client, admin, category, analysis):
    client.force_login(admin)
    client.post(
        f"/reglas/{category.pk}/limites/nuevo/", {"analysis": analysis.pk, "kind": "numero", "maximum": "20"}
    )
    limit = Limit.objects.get()
    assert client.get(f"/reglas/limites/{limit.pk}/editar/").status_code == 200
    client.post(
        f"/reglas/limites/{limit.pk}/editar/",
        {"analysis": analysis.pk, "kind": "numero", "minimum": "1", "maximum": "15"},
    )
    limit.refresh_from_db()
    assert limit.describe() == "entre 1 y 15"
    client.post(f"/reglas/limites/{limit.pk}/quitar/")
    assert not Limit.objects.exists()
    assert AuditLog.objects.filter(action="eliminar_limite").exists()


def test_plant_user_cannot_edit_limits(client, user, category, analysis):
    client.force_login(user)
    assert client.get(f"/reglas/{category.pk}/limites/nuevo/").status_code == 403
