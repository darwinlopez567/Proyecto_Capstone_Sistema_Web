from datetime import date

import pytest
from django.urls import reverse

from apps.audit.models import AuditLog
from core.models import Plant
from core.permissions import Role

from .conftest import CONTENT

pytestmark = pytest.mark.django_db
LIST = reverse("uploads:errors")


def address(name, load):
    return reverse(f"uploads:{name}", args=[load.pk])


def follow_up(response):
    return {file.load.pk: file.follow_up_badge[0] for file in response.context["files"]}


def test_preview_shows_row_column_reason_and_correction(client, owner, make_load):
    load = make_load()
    client.force_login(owner)
    response = client.get(address("error_detail", load))
    assert [error.row_number for error in response.context["page"]] == [3, 5, 7]
    for text in ("pH", "No es un número", "Escriba solo el número", "(vacío)", "Advertencia"):
        assert text in response.text


def test_preview_is_filtered_by_severity_and_column(client, owner, make_load):
    load = make_load()
    client.force_login(owner)
    url = address("error_detail", load)
    warnings = client.get(url, {"severity": "ADVERTENCIA"}).context["page"]
    by_column = client.get(url, {"column": "pH"}).context["page"]
    assert [error.row_number for error in warnings] == [5]
    assert [error.row_number for error in by_column] == [3, 7]


def test_download_delivers_the_file_and_is_recorded_once(client, owner, make_load):
    load = make_load()
    client.force_login(owner)
    response = client.get(address("error_download", load))
    assert b"".join(response.streaming_content) == CONTENT
    assert "Errores_ABA Puembo_2026-12-14_Agua S51.xlsx" in response["Content-Disposition"]
    load.refresh_from_db()
    first = load.errors_downloaded_at
    assert first is not None
    client.get(address("error_download", load))
    load.refresh_from_db()
    assert load.errors_downloaded_at == first
    assert AuditLog.objects.filter(action="descargar_errores", entity_id=str(load.pk)).count() == 2


def test_admin_download_does_not_count_as_the_owner_download(client, admin, make_load):
    load = make_load()
    client.force_login(admin)
    assert client.get(address("error_download", load)).status_code == 200
    load.refresh_from_db()
    assert load.errors_downloaded_at is None
    assert follow_up(client.get(LIST)) == {load.pk: "Sin descargar"}


def test_each_user_only_sees_the_files_of_their_loads(client, owner, admin, make_load):
    own, other, clean = make_load(), make_load(user_id=admin.pk), make_load(with_file=False)
    client.force_login(owner)
    assert set(follow_up(client.get(LIST))) == {own.pk}
    for load in (other, clean):
        assert client.get(address("error_detail", load)).status_code == 404
        assert client.get(address("error_download", load)).status_code == 404
    client.force_login(admin)
    assert set(follow_up(client.get(LIST))) == {own.pk, other.pk}


def test_user_without_the_plant_no_longer_sees_the_file(client, owner, make_load):
    load = make_load()
    owner.plants.clear()
    client.force_login(owner)
    assert client.get(address("error_download", load)).status_code == 404


def test_follow_up_tells_when_a_later_load_corrected_it(client, owner, make_load):
    replaced = make_load(is_current=False)
    rejected = make_load(status="NO_EJECUTADA", is_current=False)
    other_week = make_load(
        status="NO_EJECUTADA",
        is_current=False,
        period_start=date(2026, 11, 2),
        period_end=date(2026, 11, 8),
    )
    make_load(with_file=False, status="VALIDADA")
    client.force_login(owner)
    corrected = "Corregido y recargado"
    assert follow_up(client.get(LIST)) == {
        replaced.pk: corrected,
        rejected.pk: corrected,
        other_week.pk: "Sin descargar",
    }
    assert set(follow_up(client.get(LIST, {"follow_up": "corregido"}))) == {replaced.pk, rejected.pk}
    assert set(follow_up(client.get(LIST, {"follow_up": "sin_descargar"}))) == {other_week.pk}


def test_execution_result_links_to_the_errors(client, owner, make_load):
    load = make_load()
    client.force_login(owner)
    response = client.get(reverse("uploads:execution", args=[load.original_file_id]))
    assert address("error_detail", load) in response.text
    assert address("error_download", load) in response.text


def test_execution_with_several_plants_links_each_file(client, make_user, make_load, plant):
    other = Plant.objects.create(name="ABA Durán")
    user = make_user("varias@pronaca.com", plants=[plant, other])
    first = make_load(user_id=user.pk)
    second = make_load(user_id=user.pk, plant_id=other.pk, original_file_id=first.original_file_id)
    client.force_login(user)
    response = client.get(reverse("uploads:execution", args=[first.original_file_id]))
    assert address("error_download", first) in response.text
    assert address("error_download", second) in response.text


def test_module_permission_is_required(client, make_user):
    client.force_login(make_user("gerente@pronaca.com", Role.GENERAL_MANAGER))
    assert client.get(LIST).status_code == 403
