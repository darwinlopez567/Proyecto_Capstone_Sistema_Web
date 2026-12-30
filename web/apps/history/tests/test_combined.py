import io
import json
from datetime import date, datetime

import pytest
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from apps.audit.models import AuditLog
from apps.structures.models import StructureColumn, StructureVersion
from apps.uploads.models import LoadRow
from core.models import FileRecord

from .test_history import INDEX, download, shown

pytestmark = pytest.mark.django_db
URL = reverse("history:combined")


@pytest.fixture
def structures(catalog):
    def version(number, columns, **fields):
        item = StructureVersion.objects.create(category=catalog["antibiotics"], number=number, **fields)
        for order, (name, data_type) in enumerate(columns):
            StructureColumn.objects.create(version=item, name=name, order=order, data_type=data_type)
        return item

    old = version(1, [("Planta", "TEXTO"), ("Color", "TEXTO")])
    new = version(
        2,
        [("Fecha", "FECHA"), ("Planta", "TEXTO"), ("pH", "NUMERO")],
        is_current=True,
        sheet_name="Antibióticos",
        header_row=2,
    )
    return old, new


def add_row(load, number, data, day=date(2026, 12, 8), **fields):
    defaults = {"is_valid": True, "sampled_on": day}
    LoadRow.objects.create(load=load, number=number, data=json.dumps(data), **defaults | fields)


def sheet_rows(response):
    book = load_workbook(io.BytesIO(b"".join(response.streaming_content)))
    return book.sheetnames, [list(row) for row in book.active.iter_rows(values_only=True)]


def test_combines_the_current_rows_of_every_plant(client, admin, catalog, make_load, structures):
    old, new = structures
    puembo = make_load(structure_version_id=new.pk)
    pifo = make_load(plant="pifo", structure_version_id=old.pk)
    add_row(puembo, 2, {"Fecha": "2026-12-08T00:00:00", "Planta": "ABA Puembo", "pH": "7,5"})
    add_row(puembo, 3, {"Fecha": "2026-12-08T00:00:00", "Planta": "ABA Puembo", "pH": "9"}, is_valid=False)
    add_row(puembo, 4, {"Planta": "Reemplazada"}, is_current=False)
    add_row(pifo, 2, {"Fecha": "07/12/2026", "Planta": "Pifo & <Sur>", "Color": "Rojo"}, date(2026, 12, 7))
    client.force_login(admin)
    titles, rows = sheet_rows(client.post(URL, {"category": catalog["antibiotics"].pk}))
    assert titles == ["Antibióticos"]
    assert rows[1:] == [
        ["Fecha", "Planta", "pH", "Color"],
        ["07/12/2026", "Pifo & <Sur>", None, "Rojo"],
        [datetime(2026, 12, 8), "ABA Puembo", 7.5, None],
    ]
    assert AuditLog.objects.filter(action="descargar_combinado").count() == 1

    data = {"category": catalog["antibiotics"].pk, "start": "2026-12-08"}
    assert len(sheet_rows(client.post(URL, data))[1]) == 3


def test_without_data_explains_it(client, admin, catalog):
    client.force_login(admin)
    page = client.post(URL, {"category": catalog["water"].pk})
    assert "No hay datos cargados de esta categoría" in page.content.decode()


def test_only_the_administrator_combines(client, admin, analyst):
    client.force_login(analyst)
    assert client.get(URL).status_code == 403
    assert URL not in client.get(INDEX).content.decode()
    client.force_login(admin)
    assert URL in client.get(INDEX).content.decode()


def test_an_excel_no_longer_kept_is_listed_without_download(client, admin, make_load):
    load = make_load()
    FileRecord.objects.update(content=b"", removed_at=timezone.now())
    client.force_login(admin)
    page = client.get(INDEX)
    assert not shown(page)[load.pk].can_download
    assert "Ya no se conserva" in page.content.decode() and "Datos.xlsx" in page.content.decode()
    assert download(client, load).status_code == 404
