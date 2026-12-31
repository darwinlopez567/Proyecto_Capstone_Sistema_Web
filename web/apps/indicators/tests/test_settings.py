import json

import pytest
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.structures.models import Analysis
from apps.structures.repositories import StructureRepository
from core.revert import get_kind
from core.system_settings import BASELINE

URL = "indicators:settings"
VALUES = {
    "antes_datos_correctos": 30,
    "antes_registros_rechazados": 70,
    "antes_dias_espera": 5,
    "antes_dias_actualizar": 7,
    "antes_horas_demora": 6,
}


@pytest.fixture
def logged(client, admin):
    client.force_login(admin)
    return client


def test_saves_the_values_and_logs_only_what_changed(logged, lab):
    marked = [lab.analyses["Salmonella spp."].pk]
    logged.post(reverse(URL), VALUES | {"pathogens": marked})
    assert BASELINE.current() == VALUES
    entry = AuditLog.objects.get(action="configurar_antes")
    assert json.loads(entry.new_value) == {"Datos correctos": "30 %", "Registros rechazados": "70 %"}
    assert not AuditLog.objects.filter(action="marcar_patogenos").exists()


def test_correct_and_rejected_must_add_up(logged, lab):
    response = logged.post(reverse(URL), VALUES | {"antes_registros_rechazados": 80})
    assert "deben sumar 100 %" in response.content.decode()
    assert BASELINE.current()["antes_datos_correctos"] == 20


def test_pathogens_can_change_and_be_reverted(logged, lab):
    salmonella, mold = lab.analyses["Salmonella spp."], lab.analyses["Mohos"]
    logged.post(reverse(URL), VALUES | {"pathogens": [mold.pk]})
    assert list(Analysis.objects.filter(is_pathogen=True)) == [mold]
    entry = AuditLog.objects.get(action="marcar_patogenos")
    before = json.loads(entry.revert_data)["antes"]
    get_kind("patogenos").restore("indicadores", before)
    assert list(Analysis.objects.filter(is_pathogen=True)) == [salmonella]


def test_common_pathogens_are_marked_when_created(categories):
    save = StructureRepository().save_analysis
    names = ("E. coli", "Listeria monocytogenes", "Salmonella spp.", "Coliformes totales")
    marks = [save(None, categories[1], name=name).is_pathogen for name in names]
    assert marks == [True, True, True, False]
