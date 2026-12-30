from io import BytesIO

import pytest
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from apps.audit.models import AuditLog
from apps.history.models import Reprocess, ReprocessLoad, ReprocessProblem, ReprocessRow
from apps.rules.models import RuleVersion
from apps.uploads.models import LoadRow
from apps.uploads.repositories import ErrorFileRepository
from core.infrastructure import EltClient, EltUnavailableError

pytestmark = pytest.mark.django_db
Status = Reprocess.Status
LIST = reverse("history:reprocesses")


def url(name, reprocess):
    return reverse(f"history:{name}", args=[reprocess.pk])


@pytest.fixture
def elt(monkeypatch):
    calls = []
    monkeypatch.setattr(EltClient, "compare_reprocess", lambda self, pk: calls.append(("comparar", pk)))
    monkeypatch.setattr(EltClient, "apply_reprocess", lambda self, pk: calls.append(("aplicar", pk)))
    return calls


@pytest.fixture
def versions(catalog):
    now, category = timezone.now(), catalog["antibiotics"]
    return [
        RuleVersion.objects.create(category=category, number=1, published_at=now),
        RuleVersion.objects.create(category=category, number=2, published_at=now, is_current=True),
        RuleVersion.objects.create(category=category, number=3),
    ]


@pytest.fixture
def loads(make_load, versions):
    result = [make_load(rule_version_id=versions[0].pk), make_load(plant="pifo", name="Pifo.xlsx")]
    for load in result:
        LoadRow.objects.create(load=load, number=2, data="{}", is_valid=True)
        LoadRow.objects.create(load=load, number=3, data="{}", is_valid=False)
    LoadRow.objects.create(load=result[0], number=4, data="{}", is_valid=True, is_current=False)
    return result


@pytest.fixture
def client_admin(client, admin):
    client.force_login(admin)
    return client


@pytest.fixture
def compared(admin, catalog, versions, loads):
    """Comparación terminada: en Puembo se recupera una fila y en Pifo se rechaza otra."""
    reprocess = Reprocess.objects.create(
        category=catalog["antibiotics"], rule_version=versions[1], user=admin, status=Status.COMPARED
    )
    for load, after, rejected, recovered in [(loads[0], 2, 0, 1), (loads[1], 0, 1, 0)]:
        ReprocessLoad.objects.create(
            reprocess=reprocess,
            load=load,
            previous_rule_version_id=load.rule_version_id,
            rows=2,
            valid_before=1,
            valid_after=after,
            warnings_before=0,
            warnings_after=1,
            rejected=rejected,
            recovered=recovered,
        )
    ReprocessRow.objects.create(
        reprocess=reprocess, load=loads[0], number=3, was_valid=False, reason="pH: fuera de rango"
    )
    ReprocessRow.objects.create(
        reprocess=reprocess, load=loads[1], number=2, was_valid=True, reason="Lote: vacío"
    )
    for column, kind, before, after in [
        ("pH", "rango", 1, 0),
        ("Lote", None, 0, 1),
        ("Turno", "rango", 4, 4),
    ]:
        ReprocessProblem.objects.create(
            reprocess=reprocess, column=column, rule_type=kind, rows_before=before, rows_after=after
        )
    return reprocess


def test_solo_ofrece_categorias_con_datos_y_versiones_publicadas(client_admin, catalog, loads):
    options = client_admin.get(LIST).context["options"]
    assert list(options) == [catalog["antibiotics"].pk]
    item = options[catalog["antibiotics"].pk]
    assert (item["rows"], item["loads"], item["plants"]) == (4, 2, 2)
    assert [(v["number"], v["current"]) for v in item["versions"]] == [(2, True), (1, False)]


def test_compara_sin_pedir_archivo_ni_plantas(client_admin, catalog, versions, loads, elt):
    data = {"category": catalog["antibiotics"].pk, "version": versions[1].pk}
    response = client_admin.post(LIST, data)
    reprocess = Reprocess.objects.get()
    assert response.url == url("reprocess", reprocess)
    assert reprocess.status == Status.PENDING and elt == [("comparar", reprocess.pk)]
    assert AuditLog.objects.filter(action="comparar_reproceso", entity_id=str(reprocess.pk)).exists()
    assert "data-running" in client_admin.get(url("reprocess_status", reprocess)).content.decode()

    # Mientras uno está en marcha no se puede empezar otro de la misma categoría.
    response = client_admin.post(LIST, data)
    assert "ya tiene un reproceso en marcha" in response.content.decode()
    assert Reprocess.objects.count() == 1


def test_no_acepta_borradores_ni_versiones_de_otra_categoria(client_admin, catalog, versions, loads, elt):
    other = RuleVersion.objects.create(category=catalog["water"], number=1, published_at=timezone.now())
    for version in (versions[2], other):
        response = client_admin.post(LIST, {"category": catalog["antibiotics"].pk, "version": version.pk})
        assert response.context["form"].errors["version"]
    assert elt == []


def test_una_comparacion_nueva_descarta_la_que_estaba_por_decidir(client_admin, compared, versions, elt):
    client_admin.post(LIST, {"category": compared.category_id, "version": versions[0].pk})
    compared.refresh_from_db()
    assert compared.status == Status.DISCARDED and Reprocess.objects.count() == 2


def test_si_el_elt_no_responde_queda_como_fallido(client_admin, catalog, versions, loads, monkeypatch):
    def fail(self, pk):
        raise EltUnavailableError

    monkeypatch.setattr(EltClient, "compare_reprocess", fail)
    data = {"category": catalog["antibiotics"].pk, "version": versions[1].pk}
    html = client_admin.post(LIST, data, follow=True).content.decode()
    assert "no respondió" in html and Reprocess.objects.get().status == Status.FAILED


def test_muestra_el_resultado_antes_y_despues(client_admin, compared):
    context = client_admin.get(url("reprocess", compared)).context
    comparison = context["comparison"]
    total = comparison.total
    assert (total.rows, total.valid_before, total.valid_after) == (4, 2, 2)
    assert (total.recovered, total.rejected, comparison.loads) == (1, 1, 2)
    assert [(p.plant, p.valid_after, p.previous_rules) for p in comparison.plants] == [
        ("ABA Puembo", 2, "v1"),
        ("Congelados Pifo", 0, "Sin reglas"),
    ]
    # El motivo que no cambia no se muestra.
    assert [(p.column, p.rule, p.difference) for p in comparison.problems] == [
        ("Lote", "Revisión básica del sistema", 1),
        ("pH", "Rango numérico", -1),
    ]
    assert [(r.plant, r.number, r.was_valid) for r in context["rows"]] == [
        ("ABA Puembo", 3, False),
        ("Congelados Pifo", 2, True),
    ]


def test_filtra_y_descarga_las_filas_que_cambian(client_admin, compared, catalog):
    page = url("reprocess", compared)
    rows = client_admin.get(page, {"change": "rechazadas"}).context["rows"]
    assert [row.file for row in rows] == ["Pifo.xlsx"]
    assert (
        client_admin.get(page, {"change": "rechazadas", "plant": catalog["puembo"].pk}).context["rows"] == []
    )

    response = client_admin.get(url("reprocess_download", compared))
    sheet = load_workbook(BytesIO(b"".join(response.streaming_content))).active
    assert [[cell.value for cell in row] for row in sheet.iter_rows(min_row=2)] == [
        ["ABA Puembo", "Datos.xlsx", 3, "Rechazada", "Válida", "pH: fuera de rango"],
        ["Congelados Pifo", "Pifo.xlsx", 2, "Válida", "Rechazada", "Lote: vacío"],
    ]


def test_aplica_solo_una_comparacion_por_decidir(client_admin, compared, elt):
    client_admin.post(url("reprocess_apply", compared))
    assert elt == [("aplicar", compared.pk)]
    assert AuditLog.objects.filter(action="aplicar_reproceso").count() == 1
    Reprocess.objects.update(status=Status.APPLIED, applied_at=timezone.now())
    html = client_admin.post(url("reprocess_apply", compared), follow=True).content.decode()
    assert "ya se aplicó o se descartó" in html and "Resultado aplicado" in html
    assert len(elt) == 1


def test_descartar_no_cambia_los_datos(client_admin, compared, elt):
    client_admin.post(url("reprocess_discard", compared))
    compared.refresh_from_db()
    assert compared.status == Status.DISCARDED and elt == []
    html = client_admin.post(url("reprocess_discard", compared), follow=True).content.decode()
    assert "ya se aplicó o se descartó" in html


def test_solo_el_administrador_reprocesa(client, analyst, compared, elt):
    client.force_login(analyst)
    for name in ("reprocess", "reprocess_status", "reprocess_download"):
        assert client.get(url(name, compared)).status_code == 403
    for name in ("reprocess_apply", "reprocess_discard"):
        assert client.post(url(name, compared)).status_code == 403
    assert client.get(LIST).status_code == 403 and elt == []
    assert LIST not in client.get(reverse("history:index")).content.decode()


def test_los_errores_de_un_reproceso_no_se_envian_solos_por_correo(make_load):
    fields = {"error_file_id": 1, "rejected_rows": 1, "processed_at": timezone.now(), "status": "CON_ERRORES"}
    load = make_load(**fields)
    make_load(**fields, reprocessed_at=timezone.now())
    assert ErrorFileRepository().awaiting_email() == [load]
