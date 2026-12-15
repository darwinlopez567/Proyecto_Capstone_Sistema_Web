import json

import pytest

from apps.audit.services import DatabaseAuditLogger
from core.interfaces import AuditEntry
from core.permissions import Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


def log(user, module, action, old=None, new=None):
    DatabaseAuditLogger().log(AuditEntry(user.pk, module, action, "usuario", str(user.pk), old, new))


def test_only_admin_can_see_the_log(client, user):
    client.force_login(user)
    assert client.get("/auditoria/").status_code == 403


def test_log_shows_entries_and_changes(client, admin):
    log(
        admin,
        "usuarios",
        "editar_usuario",
        json.dumps({"Rol": "Usuario de planta"}),
        json.dumps({"Rol": "Gerente"}),
    )
    client.force_login(admin)
    response = client.get("/auditoria/")
    assert "Editó usuario" in response.text
    assert "Usuarios y permisos" in response.text
    assert "Gerente" in response.text


def test_filters_by_module_and_user(client, admin, user):
    log(admin, "usuarios", "crear_usuario")
    log(user, "acceso", "cambio_contrasena")
    client.force_login(admin)
    response = client.get("/auditoria/", {"module": "acceso", "user": user.pk})
    assert "Cambió contraseña" in response.text
    assert "Creó usuario" not in response.text.split("<tbody>")[1]


def test_invalid_date_range_shows_error(client, admin):
    client.force_login(admin)
    response = client.get("/auditoria/", {"date_from": "2026-12-10", "date_to": "2026-12-01"})
    assert "La fecha final no puede ser anterior" in response.text
