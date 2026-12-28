import io
import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook

from apps.audit.models import AuditLog
from apps.structures.models import Analysis, StructureColumn, StructureVersion
from apps.structures.services.header_import import (
    HeaderReadError,
    detected_analyses,
    detected_columns,
    pair_results,
    read_headers,
)
from core.models import Category
from core.permissions import Role

pytestmark = pytest.mark.django_db

HEADERS = [
    "ID Fisico Quimico",
    "F. INGRESO muestreo / solicitud",
    "FECHA ANÁLISIS",
    "NEGOCIO",
    "PLANTA",
    "LÍNEA",
    "CLASE muestra",
    "Grasa",
    "Grasa C/NC",
    "Proteína",
    "Proteína C/NC",
    "Dictamen Final C/NC",
]


def excel(headers, rows=(), sheet="Datos", header_row=1):
    book = Workbook()
    page = book.active
    page.title = sheet
    for _ in range(header_row - 1):
        page.append(["Informe de calidad"])
    page.append(headers)
    for row in rows:
        page.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return SimpleUploadedFile("plantilla.xlsx", buffer.getvalue())


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def category():
    return Category.objects.create(name="Físico químico", kind="CUMPLIMIENTO", frequency="MENSUAL")


def by_name(columns):
    return {c["name"]: c for c in columns}


def test_reads_exact_names_without_guessing_type_or_role():
    headers = read_headers(excel(HEADERS, header_row=3), None, 3)
    assert headers.names == HEADERS
    for column in detected_columns(headers):
        assert (column["data_type"], column["role"], column["required"]) == ("TEXTO", None, False)


def test_keeps_inner_spaces_and_removes_edge_spaces():
    headers = read_headers(excel(["  N°  CASO ", "PLANTA"]), None, 1)
    assert headers.names == ["N°  CASO", "PLANTA"]
    assert "espacios al inicio o al final" in headers.warnings[0]


def test_reports_wrong_sheet_and_empty_header():
    with pytest.raises(HeaderReadError, match="Hojas: Datos"):
        read_headers(excel(HEADERS), "Resumen", 1)
    with pytest.raises(HeaderReadError, match="no tiene nombres"):
        read_headers(excel(HEADERS), None, 5)


def test_skips_repeated_and_blank_headers():
    headers = read_headers(excel(["LOTE", None, "Lote", "PLANTA", None]), None, 1)
    assert headers.names == ["LOTE", "PLANTA"]
    assert len(headers.warnings) == 2


def test_detects_analyses_from_result_and_compliance_pairs():
    columns = detected_columns(read_headers(excel(HEADERS), None, 1))
    analyses = detected_analyses(columns, existing={"proteína"})
    assert analyses == [{"name": "Grasa", "result_column": "Grasa", "compliance_column": "Grasa C/NC"}]


def open_draft(client, category):
    client.post(f"/estructuras/{category.pk}/editar/")
    return StructureVersion.objects.get(category=category, published_at__isnull=True)


def upload(client, category, file, header_row=1, sheet=""):
    data = {"file": file, "sheet_name": sheet, "header_row": header_row}
    return client.post(f"/estructuras/{category.pk}/borrador/importar/", data)


def test_builds_a_new_structure_from_the_excel(client, admin, category):
    client.force_login(admin)
    draft = open_draft(client, category)
    response = upload(client, category, excel(HEADERS, header_row=2), header_row=2, sheet="Datos")
    assert "Revisar columnas leídas" in response.content.decode()
    response = client.post(f"/estructuras/{category.pk}/borrador/importar/aplicar/", {"analysis": ["0", "1"]})
    assert response.status_code == 302
    columns = list(StructureColumn.objects.filter(version=draft).order_by("order"))
    assert [c.name for c in columns] == HEADERS
    draft.refresh_from_db()
    assert (draft.sheet_name, draft.header_row) == ("Datos", 2)
    assert set(Analysis.objects.filter(category=category).values_list("name", flat=True)) == {
        "Grasa",
        "Proteína",
    }
    entry = AuditLog.objects.get(action="importar_estructura")
    assert json.loads(entry.new_value)["Columnas"] == len(HEADERS)


def test_keeps_existing_settings_and_does_not_suggest_renames(client, admin, category):
    client.force_login(admin)
    draft = open_draft(client, category)
    StructureColumn.objects.create(version=draft, name="PLANTA", order=1, data_type="TEXTO", role="PLANTA")
    StructureColumn.objects.create(
        version=draft, name="Proteina C/NC", order=2, data_type="CNC", required=True
    )
    response = upload(client, category, excel(["Proteína C/NC", "PLANTA", "LOTE"]))
    assert "Nombres parecidos" not in response.content.decode()
    response = client.post(f"/estructuras/{category.pk}/borrador/importar/aplicar/")
    assert response.status_code == 302
    columns = list(StructureColumn.objects.filter(version=draft).order_by("order"))
    assert [c.name for c in columns] == ["Proteína C/NC", "PLANTA", "LOTE"]
    assert (columns[0].data_type, columns[0].required) == ("TEXTO", False)
    assert columns[1].role == "PLANTA"
    assert columns[2].role is None


def test_new_structure_opens_the_excel_upload(client, admin, category):
    client.force_login(admin)
    response = client.post(f"/estructuras/{category.pk}/editar/")
    assert response.url.endswith("/borrador/importar/")


def test_empty_structure_cannot_be_built_by_hand(client, admin, category):
    client.force_login(admin)
    draft = open_draft(client, category)
    response = client.post(
        f"/estructuras/{category.pk}/borrador/columnas/nueva/", {"name": "PLANTA", "data_type": "TEXTO"}
    )
    assert "se crea desde el Excel" in response.content.decode()
    assert not draft.columns.exists()


def test_apply_without_reading_a_file_asks_to_upload_again(client, admin, category):
    client.force_login(admin)
    open_draft(client, category)
    response = client.post(f"/estructuras/{category.pk}/borrador/importar/aplicar/")
    assert response.url.endswith("/borrador/importar/")


def test_rejects_old_excel_format(client, admin, category):
    client.force_login(admin)
    open_draft(client, category)
    response = upload(client, category, SimpleUploadedFile("viejo.xls", b"x"))
    assert "los .xls antiguos" in response.content.decode()


def test_a_renamed_text_file_is_rejected_without_crashing():
    fake = io.BytesIO(b"no soy un Excel")
    with pytest.raises(HeaderReadError, match="No se pudo abrir el archivo"):
        read_headers(fake, None, 1)


def names(*headers):
    return [{"name": name} for name in headers]


def test_pairs_results_that_carry_the_unit():
    pairs = pair_results(
        names(
            "AFLATOXINA (ppb)",
            "AFLATOXINA C/NC",
            "% Sal",
            "Sal C/NC",
            "Coliformes totales UFC/g",
            "Coliformes totales C/NC",
            "Dictamen Final C/NC",
        )
    )
    assert pairs == {
        "AFLATOXINA C/NC": "AFLATOXINA (ppb)",
        "Sal C/NC": "% Sal",
        "Coliformes totales C/NC": "Coliformes totales UFC/g",
    }


def test_similar_names_are_not_mixed_up():
    pairs = pair_results(
        names(
            "pH",
            "pH C/NC",
            "pH 37°",
            "pH 37° C/NC",
            "Mesófilos aerobios UFC/g",
            "Mesófilos aerobios C/NC",
            "Mesófilos aerobios Esterilidad Comercial Ausencia (1) /Presencia (2)",
            "Mesófilos aerobios Esterilidad Comercial C/NC",
            "Mohos y Levaduras UFC/g",
            "Mohos y Levaduras C/NC",
            "Levaduras UFC/g",
            "Levaduras C/NC",
        )
    )
    assert pairs["pH C/NC"] == "pH"
    assert pairs["pH 37° C/NC"] == "pH 37°"
    assert pairs["Mesófilos aerobios C/NC"] == "Mesófilos aerobios UFC/g"
    assert pairs["Mesófilos aerobios Esterilidad Comercial C/NC"].startswith("Mesófilos aerobios Esterilidad")
    assert pairs["Levaduras C/NC"] == "Levaduras UFC/g"
    assert pairs["Mohos y Levaduras C/NC"] == "Mohos y Levaduras UFC/g"


def test_two_possible_results_are_left_unpaired():
    pairs = pair_results(names("Vacio 37 ppm", "Vacio 55 ppm", "Vacio C/NC"))
    assert pairs == {"Vacio C/NC": None}


def test_warns_and_completes_analyses_without_result(client, admin, category):
    Analysis.objects.create(category=category, name="AFLATOXINA", compliance_column="AFLATOXINA C/NC")
    client.force_login(admin)
    open_draft(client, category)
    headers = [
        "F. INGRESO muestreo / solicitud",
        "PLANTA",
        "AFLATOXINA (ppb)",
        "AFLATOXINA C/NC",
        "Olor C/NC",
    ]
    content = upload(client, category, excel(headers)).content.decode()
    assert "No se encontró la columna del resultado de: «Olor C/NC»" in content
    assert "Análisis que se completan" in content
    client.post(f"/estructuras/{category.pk}/borrador/importar/aplicar/", {"analysis": ["0"]})
    assert Analysis.objects.get(name="AFLATOXINA").result_column == "AFLATOXINA (ppb)"
    assert Analysis.objects.get(name="Olor").result_column in (None, "")
