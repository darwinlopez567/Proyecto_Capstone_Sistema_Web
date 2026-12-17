import io
import json
from datetime import date

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from openpyxl import Workbook

from apps.audit.models import AuditLog
from apps.structures.models import Analysis, StructureColumn, StructureVersion
from apps.structures.services.header_import import (
    HeaderReadError,
    detected_analyses,
    detected_columns,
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


def test_reads_headers_and_guesses_type_and_role():
    headers = read_headers(excel(HEADERS, header_row=3), None, 3)
    assert headers.names == HEADERS
    columns = by_name(detected_columns(headers))
    assert columns["F. INGRESO muestreo / solicitud"]["role"] == "FECHA_MUESTREO"
    assert columns["F. INGRESO muestreo / solicitud"]["data_type"] == "FECHA"
    assert columns["FECHA ANÁLISIS"]["role"] == "FECHA_ANALISIS"
    assert columns["Grasa"]["data_type"] == "NUMERO"
    assert columns["Grasa C/NC"]["data_type"] == "CNC"
    assert columns["Dictamen Final C/NC"]["role"] == "DICTAMEN_FINAL"
    assert columns["PLANTA"]["required"] is True
    assert columns["ID Fisico Quimico"]["role"] == "ID_MUESTRA"


def test_uses_sample_rows_to_guess_types():
    file = excel(["Muestra", "Peso", "Ingreso", "Estado"], rows=[["A1", 2.5, date(2026, 1, 5), "C"]])
    columns = by_name(detected_columns(read_headers(file, None, 1)))
    assert columns["Peso"]["data_type"] == "NUMERO"
    assert columns["Ingreso"]["data_type"] == "FECHA"
    assert columns["Estado"]["data_type"] == "CNC"
    assert columns["Muestra"]["data_type"] == "TEXTO"


def test_indicator_names_are_numbers():
    file = excel(["PLANTA", "Índice de calidad %", "Costo de no calidad USD", "MES"])
    columns = by_name(detected_columns(read_headers(file, None, 1)))
    assert columns["Índice de calidad %"]["data_type"] == "NUMERO"
    assert columns["Costo de no calidad USD"]["data_type"] == "NUMERO"
    assert columns["MES"]["data_type"] == "TEXTO"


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


def test_keeps_existing_settings_and_renames_similar_columns(client, admin, category):
    client.force_login(admin)
    draft = open_draft(client, category)
    StructureColumn.objects.create(version=draft, name="PLANTA", order=1, data_type="TEXTO", role=None)
    StructureColumn.objects.create(
        version=draft, name="Proteina C/NC", order=2, data_type="CNC", required=True
    )
    StructureColumn.objects.create(version=draft, name="Observaciones", order=3, data_type="TEXTO")
    upload(client, category, excel(["Proteína C/NC", "PLANTA", "LOTE"]))
    response = client.post(f"/estructuras/{category.pk}/borrador/importar/aplicar/", {"rename": ["0"]})
    assert response.status_code == 302
    columns = list(StructureColumn.objects.filter(version=draft).order_by("order"))
    assert [c.name for c in columns] == ["Proteína C/NC", "PLANTA", "LOTE"]
    assert columns[0].required is True
    assert columns[1].role is None
    assert columns[2].role == "LOTE"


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
