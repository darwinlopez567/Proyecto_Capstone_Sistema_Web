import json

import pytest

from apps.audit.models import AuditLog
from apps.structures.models import Analysis, StructureColumn, StructureVersion
from apps.structures.repositories import StructureRepository
from core.models import Category
from core.permissions import Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def category():
    return Category.objects.create(
        name="Antibióticos", kind="CUMPLIMIENTO", frequency="SEMANAL", deadline_day=5
    )


@pytest.fixture
def current(category):
    from django.utils import timezone

    version = StructureVersion.objects.create(
        category=category, number=1, is_current=True, published_at=timezone.now()
    )
    columns = [
        ("ID Antibioticos", "TEXTO", True, "ID_MUESTRA"),
        ("F. INGRESO muestreo / solicitud", "FECHA", True, "FECHA_MUESTREO"),
        ("PLANTA", "TEXTO", True, "PLANTA"),
        ("Tilosina", "NUMERO", False, None),
        ("Tilosina C/NC", "CNC", False, None),
    ]
    for order, (name, data_type, required, role) in enumerate(columns, start=1):
        StructureColumn.objects.create(
            version=version, name=name, order=order, data_type=data_type, required=required, role=role
        )
    Analysis.objects.create(
        category=category, name="Tilosina", result_column="Tilosina", compliance_column="Tilosina C/NC"
    )
    return version


def open_draft(client, category):
    client.post(f"/estructuras/{category.pk}/editar/")
    return StructureVersion.objects.get(category=category, published_at__isnull=True)


def test_lists_categories_with_their_current_version(client, admin, current):
    client.force_login(admin)
    response = client.get("/estructuras/")
    content = response.content.decode()
    assert "Antibióticos" in content
    assert "v1" in content


def test_detail_shows_columns_and_analyses(client, admin, category, current):
    client.force_login(admin)
    content = client.get(f"/estructuras/{category.pk}/").content.decode()
    assert "F. INGRESO muestreo / solicitud" in content
    assert "Fecha de muestreo" in content
    assert "Tilosina C/NC" in content


def test_plant_user_cannot_see_structures(client, user, category):
    client.force_login(user)
    assert client.get("/estructuras/").status_code == 403


def test_editing_creates_a_draft_copy_and_keeps_current_version(client, admin, category, current):
    client.force_login(admin)
    draft = open_draft(client, category)
    assert draft.number == 2
    assert draft.columns.count() == 5
    assert StructureRepository().current_version(category.pk) == current
    assert AuditLog.objects.filter(action="crear_borrador_estructura").exists()
    # Abrir otra vez devuelve el mismo borrador.
    open_draft(client, category)
    assert StructureVersion.objects.filter(category=category).count() == 2


def test_adds_edits_moves_and_removes_columns_in_draft(client, admin, category, current):
    client.force_login(admin)
    draft = open_draft(client, category)
    client.post(
        f"/estructuras/{category.pk}/borrador/columnas/nueva/",
        {"name": "Doxiciclina", "data_type": "NUMERO", "role": ""},
    )
    column = draft.columns.get(name="Doxiciclina")
    assert column.order == 6
    client.post(f"/estructuras/columnas/{column.pk}/mover/", {"direction": "up"})
    column.refresh_from_db()
    assert column.order == 5
    client.post(
        f"/estructuras/columnas/{column.pk}/editar/",
        {"name": "Doxiciclina", "data_type": "NUMERO", "role": "", "required": "on"},
    )
    column.refresh_from_db()
    assert column.required
    client.post(f"/estructuras/columnas/{column.pk}/quitar/")
    assert list(draft.columns.order_by("order").values_list("order", flat=True)) == [1, 2, 3, 4, 5]
    assert current.columns.count() == 5
    assert AuditLog.objects.filter(action="editar_estructura").count() == 3


def test_rejects_repeated_column_name_or_role(client, admin, category, current):
    client.force_login(admin)
    open_draft(client, category)
    url = f"/estructuras/{category.pk}/borrador/columnas/nueva/"
    response = client.post(url, {"name": "planta", "data_type": "TEXTO", "role": ""})
    assert "Ya existe la columna" in response.content.decode()
    response = client.post(url, {"name": "Fecha 2", "data_type": "FECHA", "role": "FECHA_MUESTREO"})
    assert "El rol ya está asignado" in response.content.decode()


def test_published_columns_cannot_be_edited(client, admin, current):
    client.force_login(admin)
    column = current.columns.first()
    response = client.post(f"/estructuras/columnas/{column.pk}/editar/", {"name": "X", "data_type": "TEXTO"})
    assert response.status_code == 404


def test_publish_makes_draft_current_and_logs_changes(client, admin, category, current):
    client.force_login(admin)
    draft = open_draft(client, category)
    client.post(
        f"/estructuras/{category.pk}/borrador/columnas/nueva/",
        {"name": "OBSERVACIONES", "data_type": "TEXTO", "role": ""},
    )
    client.post(f"/estructuras/{category.pk}/borrador/publicar/", {"notes": "Se agrega observaciones"})
    draft.refresh_from_db()
    current.refresh_from_db()
    assert draft.is_current and draft.published_at
    assert draft.notes == "Se agrega observaciones"
    assert not current.is_current
    assert StructureRepository().current_columns(category.pk).count() == 6
    summary = json.loads(AuditLog.objects.get(action="publicar_estructura").new_value)
    assert summary["Agregadas"] == "OBSERVACIONES"
    assert summary["Reemplaza a"] == 1


def test_publish_is_blocked_when_analysis_column_is_missing(client, admin, category, current):
    client.force_login(admin)
    draft = open_draft(client, category)
    column = draft.columns.get(name="Tilosina C/NC")
    client.post(f"/estructuras/columnas/{column.pk}/quitar/")
    response = client.get(f"/estructuras/{category.pk}/borrador/")
    assert "usa la columna de cumplimiento «Tilosina C/NC»" in response.content.decode()
    client.post(f"/estructuras/{category.pk}/borrador/publicar/")
    draft.refresh_from_db()
    assert draft.is_draft
    current.refresh_from_db()
    assert current.is_current


def test_compliance_category_needs_sampling_date(client, admin):
    category = Category.objects.create(name="Pesticidas", kind="CUMPLIMIENTO", frequency="EVENTUAL")
    client.force_login(admin)
    draft = open_draft(client, category)
    assert draft.number == 1
    StructureColumn.objects.create(version=draft, name="PLANTA", order=1, data_type="TEXTO")
    client.post(
        f"/estructuras/{category.pk}/borrador/columnas/nueva/",
        {"name": "Fecha", "data_type": "TEXTO", "role": "FECHA_MUESTREO"},
    )
    content = client.get(f"/estructuras/{category.pk}/borrador/").content.decode()
    assert "debe ser de tipo Fecha" in content


def test_discard_draft_keeps_current_version(client, admin, category, current):
    client.force_login(admin)
    open_draft(client, category)
    client.post(f"/estructuras/{category.pk}/borrador/descartar/")
    assert list(StructureVersion.objects.filter(category=category)) == [current]
    assert AuditLog.objects.filter(action="descartar_borrador_estructura").exists()


def test_inactive_category_cannot_open_draft(client, admin, category):
    category.is_active = False
    category.save()
    client.force_login(admin)
    client.post(f"/estructuras/{category.pk}/editar/")
    assert not StructureVersion.objects.filter(category=category).exists()


def test_creates_and_edits_analysis(client, admin, category, current):
    client.force_login(admin)
    url = f"/estructuras/{category.pk}/analisis/nuevo/"
    response = client.post(url, {"name": "Tilosina", "compliance_column": "Tilosina C/NC"})
    assert "Ya existe el análisis" in response.content.decode()
    response = client.post(url, {"name": "Otro"})
    assert "Elija al menos" in response.content.decode()
    client.post(
        url,
        {
            "name": "Tilosina 2",
            "unit": "ppb",
            "result_column": "Tilosina",
            "compliance_column": "Tilosina C/NC",
        },
    )
    analysis = Analysis.objects.get(name="Tilosina 2")
    assert analysis.unit == "ppb"
    client.post(f"/estructuras/analisis/{analysis.pk}/estado/", {"active": "0"})
    analysis.refresh_from_db()
    assert not analysis.is_active
    assert AuditLog.objects.filter(action__in=["crear_analisis", "desactivar_analisis"]).count() == 2


def test_compliance_column_choices_only_offer_cnc_columns(client, admin, category, current):
    client.force_login(admin)
    response = client.get(f"/estructuras/{category.pk}/analisis/nuevo/")
    choices = dict(response.context["form"].fields["compliance_column"].choices)
    assert "Tilosina C/NC" in choices
    assert "Tilosina" not in choices


def test_column_name_cannot_start_or_end_with_spaces(client, admin, category, current):
    client.force_login(admin)
    draft = open_draft(client, category)
    url = f"/estructuras/{category.pk}/borrador/columnas/nueva/"
    response = client.post(url, {"name": " LOTE ", "data_type": "TEXTO"})
    assert "espacios al inicio ni al final" in response.content.decode()
    client.post(url, {"name": "N° DE  LOTE", "data_type": "TEXTO"})
    assert draft.columns.filter(name="N° DE  LOTE").exists()


@pytest.fixture
def index_draft():
    category = Category.objects.create(name="Índices de costos", kind="INDICADOR", frequency="MENSUAL")
    draft = StructureVersion.objects.create(category=category, number=1)
    for order, name in enumerate(["Fecha", "Mes", "Planta", "ICC", "Comentarios"], start=1):
        StructureColumn.objects.create(version=draft, name=name, order=order, data_type="TEXTO")
    return draft


def test_changes_the_type_of_several_columns_at_once(client, admin, index_draft, current):
    client.force_login(admin)
    url = f"/estructuras/{index_draft.category_id}/borrador/columnas/tipo/"
    ids = list(index_draft.columns.filter(name__in=["Mes", "ICC"]).values_list("pk", flat=True))
    foreign = current.columns.get(name="PLANTA")
    client.post(url, {"column": [*ids, foreign.pk], "data_type": "NUMERO"})
    assert set(index_draft.columns.filter(data_type="NUMERO").values_list("name", flat=True)) == {
        "Mes",
        "ICC",
    }
    foreign.refresh_from_db()
    assert foreign.data_type == "TEXTO"
    assert json.loads(AuditLog.objects.get(action="editar_estructura").new_value)["Tipo"] == "Número"

    client.post(url, {"column": ids, "data_type": "OTRO"})
    client.post(url, {"data_type": "TEXTO"})
    assert index_draft.columns.filter(data_type="NUMERO").count() == 2


def test_index_structure_needs_date_plant_and_an_index(client, admin, index_draft):
    client.force_login(admin)
    url = f"/estructuras/{index_draft.category_id}/borrador/"
    problems = client.get(url).context["review"].problems
    assert [problem.split(":")[0] for problem in problems] == [
        "Falta la columna con el rol «Fecha de muestreo»",
        "Falta la columna con el rol «Planta»",
        "Ninguna columna es un índice",
    ]
    index_draft.columns.filter(name="Fecha").update(data_type="FECHA", role="FECHA_MUESTREO")
    index_draft.columns.filter(name="Planta").update(role="PLANTA")
    index_draft.columns.filter(name__in=["Mes", "ICC"]).update(data_type="NUMERO")
    # El servicio ELT registra cada índice; una columna que luego se quita no impide publicar.
    Analysis.objects.create(category=index_draft.category, name="ICP", result_column="ICP")
    context = client.get(url).context
    assert context["review"].can_publish
    assert context["index_columns"] == ["ICC"]


def test_compliance_category_needs_plant_role(client, admin):
    category = Category.objects.create(name="Pesticidas", kind="CUMPLIMIENTO", frequency="EVENTUAL")
    client.force_login(admin)
    draft = open_draft(client, category)
    StructureColumn.objects.create(
        version=draft, name="Fecha", order=1, data_type="FECHA", role="FECHA_MUESTREO", required=True
    )
    StructureColumn.objects.create(version=draft, name="PLANTA", order=2, data_type="TEXTO", required=True)
    content = client.get(f"/estructuras/{category.pk}/borrador/").content.decode()
    assert "Falta la columna con el rol «Planta»" in content
    client.post(f"/estructuras/{category.pk}/borrador/publicar/")
    draft.refresh_from_db()
    assert draft.is_draft
