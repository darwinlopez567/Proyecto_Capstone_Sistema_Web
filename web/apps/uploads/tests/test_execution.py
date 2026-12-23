from datetime import date

import pytest
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.uploads.models import Load
from core.infrastructure import EltClient, EltUnavailableError
from core.models import Category, FileRecord, Plant
from core.permissions import Role

pytestmark = pytest.mark.django_db
Status = Load.Status


@pytest.fixture
def plant():
    return Plant.objects.create(name="ABA Puembo")


@pytest.fixture
def owner(make_user, plant):
    return make_user("planta@pronaca.com", Role.PLANT_USER, plants=[plant])


@pytest.fixture
def category():
    return Category.objects.create(name="Agua")


@pytest.fixture
def make_load(owner, plant, category):
    """Carga de un archivo; las que comparten archivo son rangos de la misma subida."""

    def create(file=None, **fields):
        file = file or FileRecord.objects.create(name="Agua.xlsx", content=b"x", size=1, sha256="0" * 64)
        defaults = {
            "period_start": date(2026, 12, 14),
            "period_end": date(2026, 12, 20),
            "status": Status.PENDING,
            "is_current": False,
        }
        return Load.objects.create(
            plant_id=plant.pk,
            category_id=category.pk,
            user_id=owner.pk,
            original_file_id=file.pk,
            **(defaults | fields),
        )

    return create


@pytest.fixture
def elt(monkeypatch):
    """El ELT simulado toma las cargas del archivo, como el servicio real."""
    calls = []

    def process(self, file_id):
        calls.append(file_id)
        Load.objects.filter(original_file_id=file_id).update(status=Status.PROCESSING, message="En espera")

    monkeypatch.setattr(EltClient, "process_file", process)
    return calls


def address(name, load):
    return reverse(f"uploads:{name}", args=[load.original_file_id])


def test_execute_starts_the_elt_and_shows_the_progress(client, owner, make_load, elt):
    load = make_load()
    client.force_login(owner)
    response = client.post(address("execute", load), follow=True)
    assert elt == [load.original_file_id]
    assert response.redirect_chain[-1][0] == address("execution", load)
    assert "data-running" in response.text and "En espera" in response.text
    assert AuditLog.objects.filter(action="ejecutar_carga").exists()


def test_second_click_does_not_execute_again(client, owner, make_load, elt):
    load = make_load()
    client.force_login(owner)
    client.post(address("execute", load))
    client.post(address("execute", load))
    assert len(elt) == 1


def test_unavailable_elt_keeps_the_load_pending(client, owner, make_load, monkeypatch):
    def fail(self, file_id):
        raise EltUnavailableError

    monkeypatch.setattr(EltClient, "process_file", fail)
    load = make_load()
    client.force_login(owner)
    response = client.post(address("execute", load), follow=True)
    assert "no respondió" in response.text
    assert Load.objects.get().status == Status.PENDING
    assert not AuditLog.objects.filter(action="ejecutar_carga").exists()


def test_summary_counts_saved_and_rejected_rows(client, owner, make_load):
    load = make_load(
        status=Status.WITH_ERRORS,
        total_rows=40,
        valid_rows=35,
        rejected_rows=5,
        warning_rows=1,
        is_current=True,
    )
    client.force_login(owner)
    html = client.get(address("execution_status", load)).text
    assert "40 filas: 35 guardadas y 5 con errores" in html
    assert "data-running" not in html
    index = client.get(reverse("uploads:index")).text
    assert "35 de 40" in index


def test_several_ranges_show_each_result(client, owner, make_load):
    load = make_load(status=Status.VALID, total_rows=10, valid_rows=10, rejected_rows=0)
    file = FileRecord.objects.get()
    make_load(file, status=Status.NOT_RUN, message="No hay datos en estas fechas.")
    client.force_login(owner)
    html = client.get(address("execution_status", load)).text
    assert "Carga terminada sin errores" in html
    assert "10 / 10" in html and "No hay datos en estas fechas." in html


def test_rejected_load_explains_the_reason(client, owner, make_load):
    load = make_load(status=Status.NOT_RUN, message="Falta la columna PLANTA.")
    client.force_login(owner)
    html = client.get(address("execution", load)).text
    assert "No ejecutado" in html and "Falta la columna PLANTA." in html
    assert "Reintentar" not in html


def test_failed_load_can_be_retried(client, owner, make_load, elt):
    load = make_load(status=Status.FAILED, message="Ocurrió un error interno.")
    client.force_login(owner)
    assert "Reintentar" in client.get(address("execution", load)).text
    client.post(address("retry", load))
    assert elt == [load.original_file_id]


def test_finished_load_cannot_be_retried(client, owner, make_load, elt):
    load = make_load(status=Status.VALID, total_rows=1, valid_rows=1)
    client.force_login(owner)
    client.post(address("retry", load))
    assert elt == []


def test_retry_of_a_failed_historic_respects_the_limit(client, owner, make_load, elt):
    historic = {"is_historic": True, "period_start": None, "period_end": None}
    make_load(status=Status.VALID, **historic)
    make_load(status=Status.VALID, **historic)
    failed = make_load(status=Status.FAILED, **historic)
    client.force_login(owner)
    response = client.post(address("retry", failed), follow=True)
    assert "ya usó sus 2 cargas históricas" in response.text
    assert elt == []


def test_plant_no_longer_assigned_blocks_the_execution(client, owner, make_load, elt):
    load = make_load()
    owner.plants.clear()
    client.force_login(owner)
    response = client.post(address("execute", load), follow=True)
    assert "Ya no tiene asignada la planta" in response.text
    assert elt == []


def test_execution_is_private(client, make_user, make_load, elt):
    load = make_load(status=Status.VALID)
    client.force_login(make_user("otra@pronaca.com", Role.PLANT_USER))
    assert client.get(address("execution", load)).status_code == 404
    assert client.post(address("retry", load)).status_code == 404


def test_plant_without_data_is_not_shown_as_a_failure(client, owner, make_load, category):
    other = Plant.objects.create(name="Huevos Tambillo")
    done = make_load(status=Status.VALID, total_rows=3, valid_rows=3)
    file = FileRecord.objects.get(pk=done.original_file_id)
    empty = make_load(file, status=Status.NOT_RUN, total_rows=0, message="No hay datos en estas fechas.")
    Load.objects.filter(pk=empty.pk).update(plant_id=other.pk)
    client.force_login(owner)
    text = client.get(address("execution", done)).text
    assert "Carga terminada sin errores" in text
    assert "Sin datos" in text and "Lo que ya tenía no cambió" in text
    assert "No ejecutada" not in text
