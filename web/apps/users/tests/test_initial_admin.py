import pytest
from django.core.management import call_command

from apps.audit.models import AuditLog
from apps.users.models import User
from apps.users.services.factory import initial_admin_service
from core.permissions import Role

pytestmark = pytest.mark.django_db


def test_creates_admin_with_temporary_password():
    admin = initial_admin_service().ensure(" Admin@Pronaca.com ", "Temporal#2026")
    assert admin.email == "admin@pronaca.com" and admin.role == Role.ADMIN
    assert admin.must_change_password and admin.check_password("Temporal#2026")
    assert AuditLog.objects.filter(action="crear_administrador_inicial").exists()


def test_does_nothing_when_an_admin_already_exists(make_user):
    make_user("jefe@pronaca.com", Role.ADMIN)
    assert initial_admin_service().ensure("admin@pronaca.com", "Temporal#2026") is None
    assert not User.objects.filter(email="admin@pronaca.com").exists()


def test_does_nothing_without_env_values():
    assert initial_admin_service().ensure("", "") is None
    assert not User.objects.exists()


def test_migrate_creates_it_from_settings(settings):
    settings.INITIAL_ADMIN_EMAIL = "admin@pronaca.com"
    settings.INITIAL_ADMIN_PASSWORD = "Temporal#2026"
    call_command("migrate", verbosity=0)
    assert User.objects.get(email="admin@pronaca.com").role == Role.ADMIN
