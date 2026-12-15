import json

import pytest

from apps.audit.models import AuditLog
from apps.audit.services import DatabaseAuditLogger
from conftest import PASSWORD
from core.audit import get_audit_logger
from core.interfaces import AuditEntry

pytestmark = pytest.mark.django_db


def test_settings_use_database_logger():
    assert isinstance(get_audit_logger(), DatabaseAuditLogger)


def test_logger_saves_entry_with_user_email(user):
    old, new = json.dumps({"rol": "A"}), json.dumps({"rol": "B"})
    DatabaseAuditLogger().log(AuditEntry(user.pk, "usuarios", "editar_usuario", "usuario", "7", old, new))
    entry = AuditLog.objects.get()
    assert entry.user_email == user.email
    assert entry.module_label == "Usuarios y permisos"
    assert (entry.old_value, entry.new_value) == (old, new)


def test_entries_cannot_be_modified_or_deleted(user):
    DatabaseAuditLogger().log(AuditEntry(user.pk, "acceso", "inicio_sesion", "usuario", str(user.pk)))
    entry = AuditLog.objects.get()
    entry.action = "otra"
    with pytest.raises(PermissionError):
        entry.save()
    with pytest.raises(PermissionError):
        entry.delete()


def test_login_is_recorded_automatically_with_ip(client, user):
    client.post("/acceso/ingresar/", {"email": user.email, "password": PASSWORD}, REMOTE_ADDR="10.0.0.8")
    entry = AuditLog.objects.get(action="inicio_sesion")
    assert entry.user_id == user.pk
    assert entry.ip_address == "10.0.0.8"
    assert entry.module == "acceso"
