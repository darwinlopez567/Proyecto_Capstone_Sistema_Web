import json

import pytest
from django.core.exceptions import PermissionDenied
from django.test import RequestFactory

from apps.audit.models import AuditLog
from apps.users.models import ModulePermission
from core.decorators import module_permission_required
from core.models import Category, Plant, PlantCategory
from core.module_permissions import ASSIGNABLE, Action, normalize, role_defaults
from core.modules import Module
from core.permissions import Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def plant():
    plant = Plant.objects.create(name="Yaruquí")
    micro = Category.objects.create(name="Microbiología")
    PlantCategory.objects.create(plant=plant, category=micro)
    return plant


def test_role_defaults_match_each_role():
    assert role_defaults(Role.GENERAL_MANAGER) == {Module.INDICATORS: {Action.VIEW}}
    assert Module.UPLOADS in role_defaults(Role.PLANT_USER)
    assert Module.UPLOADS not in role_defaults(Role.PLANT_MANAGER)
    assert role_defaults(Role.ADMIN)[Module.USERS] == set(Action)


def test_normalize_adds_view_and_drops_invalid_actions():
    result = normalize({Module.UPLOADS: {Action.EXECUTE}, Module.INDICATORS: {Action.CONFIGURE}})
    assert result == {Module.UPLOADS: {Action.VIEW, Action.EXECUTE}}
    assert Module.USERS not in ASSIGNABLE


def test_user_without_rows_uses_role_defaults(make_user):
    manager = make_user("gerente@pronaca.com", Role.GENERAL_MANAGER)
    assert manager.has_module_permission(Module.INDICATORS)
    assert not manager.has_module_permission(Module.UPLOADS)


def test_saved_permissions_extend_the_role(make_user):
    manager = make_user("gerente@pronaca.com", Role.GENERAL_MANAGER)
    ModulePermission.objects.create(user=manager, module=Module.MONITORING, can_view=True)
    assert manager.has_module_permission(Module.MONITORING)
    assert not manager.has_module_permission(Module.MONITORING, Action.CONFIGURE)


def test_inactive_user_has_no_permissions(make_user):
    admin = make_user("admin2@pronaca.com", Role.ADMIN, is_active=False)
    assert not admin.has_module_permission(Module.USERS)


def test_decorator_checks_permission_on_server(rf: RequestFactory, user, admin):
    @module_permission_required(Module.RULES, Action.CONFIGURE)
    def view(request):
        return "ok"

    request = rf.get("/")
    request.user = user
    with pytest.raises(PermissionDenied):
        view(request)
    request.user = admin
    assert view(request) == "ok"


def test_plant_scope_is_checked_on_server(make_user, plant):
    other = Plant.objects.create(name="Bucay")
    analyst = make_user("a@pronaca.com", Role.PLANT_USER, plants=[plant])
    micro = Category.objects.get()
    analyst.categories.set([micro])
    assert analyst.can_access_category(plant.pk, micro.pk)
    assert not analyst.can_access_plant(other.pk)
    assert not analyst.can_access_category(plant.pk, micro.pk + 1)
    assert make_user("g@pronaca.com", Role.GENERAL_MANAGER).can_access_plant(other.pk)


def test_new_user_gets_permissions_chosen_in_the_matrix(client, admin, plant):
    client.force_login(admin)
    data = {"first_name": "Ana", "last_name": "Paz", "email": "apaz@pronaca.com", "role": Role.PLANT_MANAGER}
    client.post("/usuarios/nuevo/", data)
    client.post(
        "/usuarios/nuevo/alcance/",
        {"plants": [plant.pk], "indicadores__ver": "on", "monitoreo__configurar": "on"},
    )
    rows = {p.module: p.actions() for p in ModulePermission.objects.filter(user__email="apaz@pronaca.com")}
    assert rows == {Module.INDICATORS: {"ver"}, Module.MONITORING: {"ver", "configurar"}}


def test_admin_edits_scope_and_permissions_and_it_is_logged(client, admin, user, plant):
    micro = Category.objects.get()
    client.force_login(admin)
    page = client.get(f"/usuarios/{user.pk}/permisos/")
    assert "Permisos por módulo" in page.text
    data = {"plants": [plant.pk], "categories": [micro.pk], "carga__ver": "on", "carga__ejecutar": "on"}
    client.post(f"/usuarios/{user.pk}/permisos/", data)
    user.refresh_from_db()
    assert list(user.plants.all()) == [plant]
    assert user.permissions_by_module() == {Module.UPLOADS: {"ver", "ejecutar"}}
    entry = AuditLog.objects.get(action="cambiar_permisos")
    assert json.loads(entry.new_value)["Carga y ejecución ELT"] == "Ver, Ejecutar"
    assert json.loads(entry.old_value)["Plantas"] == "Todas"


def test_only_admin_can_edit_permissions(client, user):
    client.force_login(user)
    assert client.get(f"/usuarios/{user.pk}/permisos/").status_code == 403


def test_admin_role_has_no_matrix(client, admin):
    client.force_login(admin)
    response = client.get(f"/usuarios/{admin.pk}/permisos/")
    assert "acceso completo a todos los módulos" in response.text
