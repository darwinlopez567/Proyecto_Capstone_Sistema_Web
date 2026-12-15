import json

import pytest
from django.utils import timezone

from apps.access.models import UnlockRequest
from apps.audit.models import AuditLog
from apps.users.models import ModulePermission
from apps.users.services.account_admin import AccountActionError
from apps.users.services.factory import account_admin_service
from conftest import PASSWORD
from core.models import OutboxEmail, Plant
from core.modules import Module
from core.permissions import Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def locked_user(make_user):
    user = make_user("bloqueado@pronaca.com", locked_at=timezone.now(), failed_login_attempts=3)
    UnlockRequest.objects.create(user=user, reason="Olvidé mi clave")
    return user


def edit_data(user, **changes):
    data = {
        "first_name": user.first_name,
        "last_name": user.last_name,
        "email": user.email,
        "role": user.role,
    }
    return data | changes


def test_admin_edits_user_data_and_it_is_logged(client, admin, user):
    client.force_login(admin)
    client.post(f"/usuarios/{user.pk}/editar/", edit_data(user, first_name="Lucía"))
    user.refresh_from_db()
    assert user.first_name == "Lucía"
    entry = AuditLog.objects.get(action="editar_usuario")
    assert json.loads(entry.old_value)["Nombres"] == "Laura"
    assert json.loads(entry.new_value)["Nombres"] == "Lucía"


def test_email_cannot_repeat_another_user(client, admin, user):
    client.force_login(admin)
    response = client.post(f"/usuarios/{user.pk}/editar/", edit_data(user, email=admin.email))
    assert "Ya existe un usuario con este correo" in response.text


def test_role_change_resets_permissions_and_scope(client, admin, user):
    plant = Plant.objects.create(name="Yaruquí")
    user.plant_id = plant.pk
    user.save()
    ModulePermission.objects.create(user=user, module=Module.RULES, can_view=True, can_configure=True)
    client.force_login(admin)
    client.post(f"/usuarios/{user.pk}/editar/", edit_data(user, role=Role.GENERAL_MANAGER))
    user = type(user).objects.get(pk=user.pk)
    assert user.plant_id is None
    assert user.permissions_by_module() == {Module.INDICATORS: {"ver"}}


def test_role_change_to_plant_role_asks_for_plant(client, admin, make_user):
    manager = make_user("gerente@pronaca.com", Role.GENERAL_MANAGER)
    client.force_login(admin)
    response = client.post(f"/usuarios/{manager.pk}/editar/", edit_data(manager, role=Role.PLANT_MANAGER))
    assert response.url == f"/usuarios/{manager.pk}/permisos/"


def test_admin_cannot_change_own_role_or_deactivate_itself(client, admin):
    client.force_login(admin)
    response = client.post(f"/usuarios/{admin.pk}/editar/", edit_data(admin, role=Role.PLANT_USER))
    assert "No puede cambiar el rol de su propia cuenta" in response.text
    client.post(f"/usuarios/{admin.pk}/estado/", {"active": "0"})
    admin.refresh_from_db()
    assert admin.is_active


def test_deactivated_user_cannot_log_in_and_loses_session(client, admin, user):
    client.force_login(user)
    admin_client = type(client)()
    admin_client.force_login(admin)
    admin_client.post(f"/usuarios/{user.pk}/estado/", {"active": "0"})
    user.refresh_from_db()
    assert not user.is_active
    assert client.get("/").status_code == 302
    response = client.post("/acceso/ingresar/", {"email": user.email, "password": PASSWORD})
    assert response.status_code == 200
    assert AuditLog.objects.filter(action="desactivar_usuario").exists()


def test_admin_reactivates_user(client, admin, make_user):
    inactive = make_user("inactivo@pronaca.com", is_active=False)
    client.force_login(admin)
    client.post(f"/usuarios/{inactive.pk}/estado/", {"active": "1"})
    inactive.refresh_from_db()
    assert inactive.is_active


def test_unlock_assigns_temporary_password_and_closes_request(client, admin, locked_user):
    client.force_login(admin)
    client.post(f"/usuarios/{locked_user.pk}/desbloquear/")
    locked_user.refresh_from_db()
    assert not locked_user.is_locked and locked_user.failed_login_attempts == 0
    assert locked_user.must_change_password
    request = UnlockRequest.objects.get()
    assert request.status == UnlockRequest.Status.ATTENDED and request.resolved_by == admin
    email = OutboxEmail.objects.get(to=locked_user.email)
    password = email.body.split("Contraseña temporal: ")[1].split()[0]
    assert locked_user.check_password(password)
    assert AuditLog.objects.filter(action="desbloqueo_cuenta", user_id=admin.pk).exists()


def test_reject_unlock_keeps_account_locked_and_notifies(client, admin, locked_user):
    client.force_login(admin)
    request = UnlockRequest.objects.get()
    client.post(f"/usuarios/solicitudes/{request.pk}/rechazar/")
    request.refresh_from_db()
    locked_user.refresh_from_db()
    assert request.status == UnlockRequest.Status.REJECTED
    assert locked_user.is_locked
    assert OutboxEmail.objects.filter(to=locked_user.email, subject__icontains="rechazada").exists()


def test_resend_temporary_password(client, admin, user):
    client.force_login(admin)
    client.post(f"/usuarios/{user.pk}/contrasena-temporal/")
    user.refresh_from_db()
    assert user.must_change_password
    assert not user.check_password(PASSWORD)
    assert AuditLog.objects.filter(action="reenviar_contrasena").exists()


def test_actions_require_post_and_admin(client, admin, user):
    client.force_login(admin)
    assert client.get(f"/usuarios/{user.pk}/estado/").status_code == 405
    client.force_login(user)
    assert client.post(f"/usuarios/{admin.pk}/estado/", {"active": "0"}).status_code == 403
    assert client.get(f"/usuarios/{admin.pk}/editar/").status_code == 403


def test_next_cannot_redirect_outside(client, admin, user):
    client.force_login(admin)
    response = client.post(f"/usuarios/{user.pk}/estado/", {"active": "0", "next": "https://malo.com/"})
    assert response.url == f"/usuarios/{user.pk}/editar/"


def test_list_shows_unlock_request_with_actions(client, admin, locked_user):
    client.force_login(admin)
    response = client.get("/usuarios/")
    assert "Desbloquear y asignar clave temporal" in response.text
    assert "Olvidé mi clave" in response.text


def test_last_admin_cannot_be_removed(admin, user):
    service = account_admin_service()
    with pytest.raises(AccountActionError, match="al menos un administrador"):
        service.set_active(admin, user, False)
