import pytest
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory

from core.decorators import role_required
from core.menu import build_menu
from core.permissions import Role


@pytest.mark.django_db
def test_menu_only_shows_registered_routes(make_user):
    admin = make_user("admin@pronaca.com", Role.ADMIN)
    sections = build_menu(admin, "/")
    labels = [item["label"] for section in sections for item in section["items"]]
    assert labels == [
        "Inicio",
        "Monitoreo y alertas",
        "Carga y ejecución ELT",
        "Archivos con errores",
        "Histórico y reproceso",
        "Reapertura de periodos",
        "Estructuras",
        "Reglas de validación",
        "Calendario de entregas",
        "Cierre y archivos",
        "Usuarios y permisos",
        "Trazabilidad",
    ]


@pytest.mark.django_db
def test_menu_hides_modules_without_permission(user):
    labels = [item["label"] for section in build_menu(user, "/") for item in section["items"]]
    assert labels == [
        "Inicio",
        "Monitoreo y alertas",
        "Carga y ejecución ELT",
        "Archivos con errores",
        "Histórico y reproceso",
        "Reapertura de periodos",
    ]


def test_role_required_blocks_other_roles(rf: RequestFactory):
    @role_required(Role.ADMIN)
    def view(request):
        return "ok"

    request = rf.get("/")
    request.user = type("U", (), {"role": Role.PLANT_USER})()
    with pytest.raises(PermissionDenied):
        view(request)
    request.user.role = Role.ADMIN
    assert view(request) == "ok"


@pytest.mark.django_db
def test_home_shows_user_data(client, user):
    client.force_login(user)
    response = client.get("/")
    assert "Hola, Laura" in response.text
    assert "Usuario de planta" in response.text


@pytest.mark.django_db
def test_custom_404_page(client, user):
    client.force_login(user)
    response = client.get("/no-existe/")
    assert response.status_code == 404
    assert "Página no encontrada" in response.text
