import pytest

from apps.structures.models import StructureColumn, StructureVersion
from apps.structures.services.sql_fields import connect_columns, july_table, july_tables, matching_field
from apps.structures.services.structure_checks import review_structure
from core.models import Category
from core.permissions import Role

from .test_header_import import excel, open_draft, upload

pytestmark = pytest.mark.django_db

ANTIBIOTICS = july_tables()["Antibioticos"]


def category_named(name, view=None):
    return Category(name=name, kind="CUMPLIMIENTO", powerbi_view=view)


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


def test_finds_the_july_table_of_each_category():
    assert july_table(category_named("Físico-químico"))[0] == "Fisico_Quimico"
    assert july_table(category_named("Metales pesados"))[0] == "Metales_Pesados_y_Minerales"
    assert july_table(category_named("Otra", view="Pesticidas"))[0] == "Pesticidas"
    assert july_table(category_named("Índices de calidad")) is None


@pytest.mark.parametrize(
    ("header", "sql_field"),
    [
        ("N° CASO código de muestra", "Numero_caso_codigo_de_muestra"),
        ("F. INGRESO muestreo / solicitud", "Fecha_ingreso_muestreo_solicitud"),
        ("planta", "Planta"),
        ("Tilosina C/NC", "Tilosina_C_NC"),
    ],
)
def test_joins_headers_written_differently(header, sql_field):
    assert matching_field(header, ANTIBIOTICS) == sql_field


def test_units_percent_and_presence_marks():
    fields = july_tables()["Fisico_Quimico"]
    assert matching_field("Densidad (g/cm3)", fields) == "Densidad_Gcm3"
    assert matching_field("% Sal", fields) == "Sal"
    assert matching_field("Daño Mecanico % C/NC", fields) == "Dano_Mecanico_Porcentaje_C_NC"
    micro = july_tables()["Microbiologia"]
    assert matching_field("Salmonella spp. Ausencia (1) /Presencia (2)", micro) == (
        "Salmonella_Spp_Ausencia_Presencia"
    )


def test_reports_missing_columns_and_unused_fields():
    result = connect_columns(category_named("Antibióticos"), ["PLANTA", "COLOR"])
    assert result.fields == {"PLANTA": "Planta"}
    assert result.missing == ["COLOR"]
    assert "Planta" not in result.unused and len(result.unused) == len(ANTIBIOTICS) - 1
    assert not result.complete


def test_keeps_a_field_chosen_by_hand():
    result = connect_columns(category_named("Antibióticos"), ["Código planta"], {"Código planta": "planta"})
    assert result.fields == {"Código planta": "Planta"}


def test_draft_review_says_when_everything_is_connected():
    category = Category.objects.create(name="Pesticidas", kind="CUMPLIMIENTO", frequency="EVENTUAL")
    version = StructureVersion.objects.create(category=category, number=1)
    for order, name in enumerate(july_tables()["Pesticidas"], start=1):
        StructureColumn.objects.create(
            version=version, name=name.replace("_", " "), order=order, powerbi_name=name
        )
    review = review_structure(category, list(version.columns.all()), [])
    assert review.sql_ok == "Todas las columnas se conectan con su campo de la tabla SQL Pesticidas."
    version.columns.filter(order=1).update(name="Otra cosa", powerbi_name="Otra_cosa")
    review = review_structure(category, list(version.columns.all()), [])
    assert not review.sql_ok
    assert any("Columnas sin campo en la tabla SQL Pesticidas: «Otra cosa»" in w for w in review.warnings)


def test_import_shows_the_window_and_saves_the_sql_names(client, admin):
    category = Category.objects.create(name="Antibióticos", kind="CUMPLIMIENTO", frequency="SEMANAL")
    client.force_login(admin)
    draft = open_draft(client, category)
    page = upload(client, category, excel(["N° CASO código de muestra", "PLANTA", "COLOR"])).content.decode()
    assert "Hay columnas sin conectar" in page and "COLOR" in page
    client.post(f"/estructuras/{category.pk}/borrador/importar/aplicar/")
    names = dict(StructureColumn.objects.filter(version=draft).values_list("name", "powerbi_name"))
    assert names["N° CASO código de muestra"] == "Numero_caso_codigo_de_muestra"
    assert names["PLANTA"] == "Planta" and names["COLOR"] == "COLOR"
    page = upload(client, category, excel([f.replace("_", " ") for f in ANTIBIOTICS])).content.decode()
    assert "Todas las columnas están conectadas" in page
