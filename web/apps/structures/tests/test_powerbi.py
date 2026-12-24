import json

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.structures.models import StructureColumn, StructureVersion
from apps.structures.services.powerbi_names import default_column_name, default_view_name
from apps.structures.services.powerbi_views import build_view_sql
from core.models import Category
from core.permissions import Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def category():
    return Category.objects.create(name="Antibióticos", kind="CUMPLIMIENTO", frequency="SEMANAL")


def add_columns(version, columns):
    for order, (name, data_type, role) in enumerate(columns, start=1):
        StructureColumn.objects.create(
            version=version, name=name, order=order, data_type=data_type, role=role
        )


@pytest.fixture
def draft(category):
    version = StructureVersion.objects.create(category=category, number=1)
    add_columns(
        version,
        [
            ("ID Antibioticos", "TEXTO", "ID_MUESTRA"),
            ("F. INGRESO muestreo / solicitud", "FECHA", "FECHA_MUESTREO"),
            ("PLANTA", "TEXTO", "PLANTA"),
            ("Tilosina C/NC", "CNC", None),
        ],
    )
    return version


def test_default_names_follow_the_july_style():
    assert default_column_name("Tetra/Oxi/Clortetraciclina C/NC") == "Tetra_Oxi_Clortetraciclina_C_NC"
    assert default_column_name("N° INFORME") == "N_INFORME"
    assert default_column_name("# de análisis realizados") == "#_de_análisis_realizados"
    assert default_view_name("Físico químico") == "Fisico_quimico"


def test_view_sql_reads_valid_rows_with_the_powerbi_names(category, draft):
    columns = list(draft.columns.order_by("order"))
    columns[0].powerbi_name = "ID_Antibioticos"
    sql = build_view_sql(category, columns)
    assert sql.startswith("CREATE OR ALTER VIEW dbo.[Antibioticos]")
    assert "AS [ID_Antibioticos]" in sql and "AS [Tilosina_C_NC]" in sql
    assert "TRY_CONVERT(DATE" in sql
    assert "j.k = N'F. INGRESO muestreo / solicitud'" in sql
    assert f"c.categoria_id = {category.pk}" in sql and "f.es_valida = 1" in sql


def test_names_quote_dangerous_characters(category, draft):
    column = draft.columns.first()
    column.name = "Nombre 'raro'"
    sql = build_view_sql(category, [column])
    assert "N'Nombre ''raro'''" in sql


def test_admin_saves_view_and_column_names(client, admin, category, draft):
    client.force_login(admin)
    url = f"/estructuras/{category.pk}/borrador/powerbi/"
    page = client.get(url).content.decode()
    assert 'value="Antibioticos"' in page and 'value="Tilosina_C_NC"' in page
    columns = list(draft.columns.order_by("order"))
    data = {"view": "Antibioticos", **{f"col_{c.pk}": default_column_name(c.name) for c in columns}}
    data[f"col_{columns[0].pk}"] = "Id_Antibioticos"
    response = client.post(url, data)
    assert response.status_code == 302
    columns[0].refresh_from_db()
    category.refresh_from_db()
    assert columns[0].powerbi_name == "Id_Antibioticos" and category.powerbi_view == "Antibioticos"
    entry = AuditLog.objects.get(action="nombres_powerbi")
    assert json.loads(entry.new_value)["ID Antibioticos"] == "Id_Antibioticos"


@pytest.mark.parametrize(
    ("view", "column", "message"),
    [
        ("Dim_Planta", "A", "vista fija del modelo de julio"),
        ("Antibioticos", " A", "espacios al inicio ni al final"),
        ("Antibioticos", "Tabla]", "carácter ]"),
    ],
)
def test_rejects_invalid_names(client, admin, category, draft, view, column, message):
    client.force_login(admin)
    columns = list(draft.columns.order_by("order"))
    data = {"view": view, **{f"col_{c.pk}": f"X{c.pk}" for c in columns}}
    data[f"col_{columns[0].pk}"] = column
    response = client.post(f"/estructuras/{category.pk}/borrador/powerbi/", data, follow=True)
    assert message in response.content.decode()


def test_repeated_column_names_are_rejected(client, admin, category, draft):
    client.force_login(admin)
    data = {"view": "Antibioticos", **{f"col_{c.pk}": "Mismo" for c in draft.columns.all()}}
    response = client.post(f"/estructuras/{category.pk}/borrador/powerbi/", data, follow=True)
    assert "está repetido" in response.content.decode()


def test_publish_refreshes_the_view(client, admin, category, draft, monkeypatch):
    refreshed = []
    monkeypatch.setattr(
        "apps.structures.services.powerbi_views.PowerBIViews.refresh", lambda self, c: refreshed.append(c.pk)
    )
    client.force_login(admin)
    client.post(f"/estructuras/{category.pk}/borrador/publicar/")
    draft.refresh_from_db()
    assert draft.is_current and refreshed == [category.pk]


def test_new_draft_keeps_the_powerbi_names(client, admin, category, draft):
    draft.published_at, draft.is_current = timezone.now(), True
    draft.save()
    draft.columns.filter(name="ID Antibioticos").update(powerbi_name="ID_Antibioticos")
    client.force_login(admin)
    client.post(f"/estructuras/{category.pk}/editar/")
    new = StructureVersion.objects.get(category=category, published_at__isnull=True)
    assert new.columns.get(name="ID Antibioticos").powerbi_name == "ID_Antibioticos"
