from datetime import date

import pytest
from django.urls import reverse

from apps.uploads.models import Load, LoadRow
from core.infrastructure import EltClient
from core.models import Plant

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("periods_open")]


@pytest.fixture
def loaded(make_load, admin):
    """Datos que ya cargó otra persona: dos días de la semana y uno de otra fecha."""
    load = make_load(with_file=False, user_id=admin.pk)
    for number, day in enumerate((14, 14, 16, 2), start=2):
        LoadRow.objects.create(
            load=load, number=number, data="{}", is_valid=True, sampled_on=date(2026, 12, day)
        )
    return load


@pytest.fixture
def pending(make_load):
    return make_load(with_file=False, status=Load.Status.PENDING, is_current=False)


@pytest.fixture
def elt(monkeypatch):
    calls = []
    monkeypatch.setattr(EltClient, "process_file", lambda self, file_id: calls.append(file_id))

    def check(self, file_id):
        counts = [
            {"carga_id": load.pk, "planta": "ABA Puembo", "inicio": None, "fin": None, "filas": 5}
            for load in Load.objects.filter(original_file_id=file_id)
        ]
        return {
            "puede_ejecutar": True,
            "errores": [],
            "avisos": [],
            "filas_archivo": 5,
            "filas_a_cargar": 5,
            "filas_fuera_de_fechas": 0,
            "filas_otras_plantas": 0,
            "fecha_inicial": "2026-12-01",
            "fecha_final": "2026-12-15",
            "cargas": counts,
            "vista_previa": {"columnas": [], "filas": []},
        }

    monkeypatch.setattr(EltClient, "check_file", check)
    return calls


def verify(client, load):
    return client.get(reverse("uploads:verification", args=[load.original_file_id]))


def execute(client, load, **data):
    return client.post(reverse("uploads:execute", args=[load.original_file_id]), data, follow=True)


def test_dates_already_loaded_are_warned_with_their_author(client, owner, loaded, pending, elt):
    client.force_login(owner)
    page = verify(client, pending)
    (overlap,) = page.context["overlaps"]
    assert (overlap.first_day, overlap.last_day) == (date(2026, 12, 14), date(2026, 12, 16))
    assert (overlap.days, overlap.rows, overlap.user) == (2, 3, "Laura Mora")
    assert "Estas fechas ya tienen datos cargados" in page.content.decode()


def test_historic_load_uses_the_dates_of_its_excel(client, owner, loaded, pending, elt):
    Load.objects.filter(pk=pending.pk).update(is_historic=True, period_start=None, period_end=None)
    client.force_login(owner)
    (overlap,) = verify(client, pending).context["overlaps"]
    assert (overlap.first_day, overlap.last_day) == (date(2026, 12, 2), date(2026, 12, 14))


def test_other_dates_plants_and_replaced_rows_are_not_warned(client, owner, loaded, pending, elt):
    LoadRow.objects.filter(sampled_on=date(2026, 12, 14)).update(is_current=False)
    LoadRow.objects.filter(sampled_on=date(2026, 12, 16)).update(is_valid=False)
    other = Plant.objects.create(name="Congelados Pifo")
    client.force_login(owner)
    assert verify(client, pending).context["overlaps"] == []
    LoadRow.objects.update(is_current=True, is_valid=True)
    Load.objects.filter(pk=loaded.pk).update(plant_id=other.pk)
    assert verify(client, pending).context["overlaps"] == []


def test_execution_needs_the_warning_to_be_reviewed(client, owner, loaded, pending, elt):
    client.force_login(owner)
    page = execute(client, pending)
    assert "Alguien cargó datos de esas fechas" in page.content.decode() and not elt
    execute(client, pending, reviewed=verify(client, pending).context["reviewed"])
    assert elt == [pending.original_file_id]
