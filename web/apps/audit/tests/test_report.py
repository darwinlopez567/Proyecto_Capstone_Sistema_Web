import json

import pytest

from apps.audit.models import AuditLog
from apps.audit.services import DatabaseAuditLogger
from core.interfaces import AuditEntry
from core.modules import Module
from core.permissions import Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


def log(user, action="editar_usuario", module=Module.USERS):
    old = json.dumps({"Rol": "Usuario de planta"})
    new = json.dumps({"Rol": "Gerente de planta"})
    DatabaseAuditLogger().log(AuditEntry(user.pk, module, action, "usuario", "7", old, new))


def test_page_shows_the_report_form(client, admin):
    client.force_login(admin)
    response = client.get("/auditoria/informe/")
    assert "Descargar informe de bitácora" in response.text


def test_downloads_pdf_of_the_month_and_logs_it(client, admin):
    log(admin)
    log(admin, "procesar_carga", Module.UPLOADS)
    client.force_login(admin)
    month = AuditLog.objects.first().created_at.strftime("%Y-%m")
    response = client.get("/auditoria/informe/", {"period": "mes", "month": month})
    assert response["Content-Type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    assert "attachment" in response["Content-Disposition"]
    entry = AuditLog.objects.get(action="exportar_bitacora")
    assert json.loads(entry.new_value)["Registros"] == 2


def test_range_needs_both_dates(client, admin):
    client.force_login(admin)
    response = client.get("/auditoria/informe/", {"period": "rango", "date_from": "2026-12-01"})
    assert "Indique la fecha inicial y la final" in response.text


def test_whole_log_with_filters_and_empty_result(client, admin):
    client.force_login(admin)
    response = client.get("/auditoria/informe/", {"period": "todo", "module": Module.RULES})
    assert response.content.startswith(b"%PDF")


def test_plant_user_cannot_download(client, user):
    client.force_login(user)
    assert client.get("/auditoria/informe/", {"period": "todo"}).status_code == 403
