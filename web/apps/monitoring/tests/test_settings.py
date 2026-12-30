import pytest
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.audit.services.factory import revert_service
from core.models import Parameter
from core.parameters import get_int_parameter
from core.permissions import Role

pytestmark = pytest.mark.django_db
URL = reverse("monitoring:settings")
VALUES = {
    "dias_gracia_entrega": 3,
    "dias_ventana_reapertura": 3,
    "conservar_solo_ultimo_excel": 1,
    "tamano_max_archivo_mb": 50,
}


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


def test_admin_changes_the_settings_and_can_revert_them(client, admin):
    Parameter.objects.create(key="tamano_max_archivo_mb", value="50", description="Tamaño")
    client.force_login(admin)
    client.post(URL, VALUES | {"dias_gracia_entrega": 5, "tamano_max_archivo_mb": 80})
    assert get_int_parameter("dias_gracia_entrega", 3) == 5
    assert Parameter.objects.get(pk="tamano_max_archivo_mb").description == "Tamaño"
    entry = AuditLog.objects.get(action="configurar_cierre")
    assert "5 días" in entry.new_value and "80 MB" in entry.new_value and "Excel" not in entry.old_value[:20]

    revert_service().revert(entry, admin, "Fue un error")
    assert get_int_parameter("dias_gracia_entrega", 9) == 3
    assert get_int_parameter("tamano_max_archivo_mb", 9) == 50


def test_saving_without_changes_is_not_logged(client, admin):
    client.force_login(admin)
    page = client.post(URL, VALUES, follow=True)
    assert "No había cambios por guardar." in page.content.decode()
    assert not AuditLog.objects.filter(action="configurar_cierre").exists()


@pytest.mark.parametrize(
    "changes", [{"dias_gracia_entrega": -1}, {"dias_gracia_entrega": "x"}, {"tamano_max_archivo_mb": 0}]
)
def test_invalid_values_are_rejected(client, admin, changes):
    client.force_login(admin)
    assert "Escriba un número entero" in client.post(URL, VALUES | changes).content.decode()
    assert not Parameter.objects.exists()


def test_plant_user_cannot_open_it(client, user):
    client.force_login(user)
    assert client.get(URL).status_code == 403
