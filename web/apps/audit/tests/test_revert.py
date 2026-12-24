import json

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.structures.models import StructureColumn, StructureVersion
from core.models import Category, Plant
from core.permissions import Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def category():
    return Category.objects.create(name="Antibióticos", kind="CUMPLIMIENTO", frequency="MENSUAL")


def last(action):
    return AuditLog.objects.filter(action=action).latest("pk")


def test_reverts_catalog_edit_and_logs_reason(client, admin, category):
    client.force_login(admin)
    url = f"/estructuras/catalogos/categorias/{category.pk}/editar/"
    client.post(url, {"name": "Antibióticos aves", "kind": "CUMPLIMIENTO", "frequency": "MENSUAL"})
    entry = last("editar_catalogo")

    preview = client.get(f"/auditoria/{entry.pk}/revertir/").content.decode()
    assert "Antibióticos aves" in preview and "Después de revertir" in preview

    response = client.post(f"/auditoria/{entry.pk}/revertir/", {"motivo": "Nombre equivocado"})
    assert response.status_code == 302
    category.refresh_from_db()
    assert category.name == "Antibióticos"
    revert = last("revertir_cambio")
    assert revert.reverts_id == entry.pk
    assert json.loads(revert.new_value)["Motivo"] == "Nombre equivocado"
    assert entry.pk in {e.pk for e in AuditLog.objects.all()}

    index = client.get("/auditoria/").content.decode()
    assert "Revertido" in index


def test_requires_reason(client, admin, category):
    client.force_login(admin)
    client.post(f"/estructuras/catalogos/categorias/{category.pk}/estado/", {"active": "0", "confirmed": "1"})
    entry = last("desactivar_catalogo")
    response = client.post(f"/auditoria/{entry.pk}/revertir/", {"motivo": "  "})
    assert "Escriba el motivo" in response.content.decode()
    category.refresh_from_db()
    assert category.is_active is False


def test_undo_create_deactivates_instead_of_deleting(client, admin):
    client.force_login(admin)
    client.post("/estructuras/catalogos/plantas/nuevo/", {"name": "Aves Yaruquí"})
    entry = last("crear_catalogo")
    client.post(f"/auditoria/{entry.pk}/revertir/", {"motivo": "Creada por error"})
    plant = Plant.objects.get(name="Aves Yaruquí")
    assert plant.is_active is False


def test_blocks_revert_when_item_changed_later(client, admin, category):
    client.force_login(admin)
    url = f"/estructuras/catalogos/categorias/{category.pk}/editar/"
    client.post(url, {"name": "Primero", "kind": "CUMPLIMIENTO", "frequency": "MENSUAL"})
    first = last("editar_catalogo")
    client.post(url, {"name": "Segundo", "kind": "CUMPLIMIENTO", "frequency": "MENSUAL"})

    response = client.post(f"/auditoria/{first.pk}/revertir/", {"motivo": "x"})
    assert "cambió después" in response.content.decode()
    category.refresh_from_db()
    assert category.name == "Segundo"


def test_cannot_revert_twice_and_revert_can_be_undone(client, admin, category):
    client.force_login(admin)
    url = f"/estructuras/catalogos/categorias/{category.pk}/editar/"
    client.post(url, {"name": "Otro", "kind": "CUMPLIMIENTO", "frequency": "MENSUAL"})
    entry = last("editar_catalogo")
    client.post(f"/auditoria/{entry.pk}/revertir/", {"motivo": "x"})
    assert "Ya se revirtió" in client.get(f"/auditoria/{entry.pk}/revertir/").content.decode()

    revert = last("revertir_cambio")
    client.post(f"/auditoria/{revert.pk}/revertir/", {"motivo": "Sí estaba bien"})
    category.refresh_from_db()
    assert category.name == "Otro"


def test_reverts_user_role_and_keeps_one_admin(client, admin, make_user):
    other = make_user("otro@pronaca.com", Role.PLANT_USER)
    client.force_login(admin)
    data = {"first_name": other.first_name, "last_name": other.last_name, "email": other.email}
    client.post(f"/usuarios/{other.pk}/editar/", data | {"role": Role.GENERAL_MANAGER})
    entry = last("editar_usuario")
    client.post(f"/auditoria/{entry.pk}/revertir/", {"motivo": "Rol equivocado"})
    other.refresh_from_db()
    assert other.role == Role.PLANT_USER


def test_does_not_leave_system_without_admins(client, admin, make_user):
    second = make_user("admin2@pronaca.com", Role.PLANT_USER)
    client.force_login(admin)
    data = {"first_name": second.first_name, "last_name": second.last_name, "email": second.email}
    client.post(f"/usuarios/{second.pk}/editar/", data | {"role": Role.ADMIN})
    promoted = last("editar_usuario")
    client.force_login(second)
    client.post(f"/usuarios/{admin.pk}/estado/", {"active": "0"})
    admin.refresh_from_db()
    assert admin.is_active is False
    response = client.post(f"/auditoria/{promoted.pk}/revertir/", {"motivo": "x"})
    assert "al menos un administrador" in response.content.decode()
    second.refresh_from_db()
    assert second.role == Role.ADMIN


def test_reverts_structure_activation(client, admin, category):
    v1, v2 = (
        StructureVersion.objects.create(
            category=category, number=n, is_current=n == 2, published_at=timezone.now()
        )
        for n in (1, 2)
    )
    for item in (v1, v2):
        StructureColumn.objects.create(
            version=item,
            name="FECHA muestreo",
            order=1,
            data_type="FECHA",
            required=True,
            role="FECHA_MUESTREO",
        )
        StructureColumn.objects.create(
            version=item, name="PLANTA", order=2, data_type="TEXTO", required=True, role="PLANTA"
        )
    client.force_login(admin)
    client.post(f"/estructuras/{category.pk}/versiones/1/activar/")
    entry = last("activar_estructura")
    client.post(f"/auditoria/{entry.pk}/revertir/", {"motivo": "Volver a la v2"})
    v1.refresh_from_db()
    v2.refresh_from_db()
    assert v2.is_current and not v1.is_current


def test_only_admin_sees_and_uses_revert(client, make_user, category, admin):
    client.force_login(admin)
    client.post(f"/estructuras/catalogos/categorias/{category.pk}/estado/", {"active": "0", "confirmed": "1"})
    entry = last("desactivar_catalogo")
    manager = make_user("gerente@pronaca.com", Role.GENERAL_MANAGER)
    client.force_login(manager)
    assert client.post(f"/auditoria/{entry.pk}/revertir/", {"motivo": "x"}).status_code == 403


def test_logins_are_not_revertible(client, admin):
    client.force_login(admin)
    entry = AuditLog.objects.create(
        user_id=admin.pk,
        module="acceso",
        action="iniciar_sesion",
        entity="usuario",
        created_at=timezone.now(),
    )
    assert "no se puede revertir" in client.get(f"/auditoria/{entry.pk}/revertir/").content.decode()
