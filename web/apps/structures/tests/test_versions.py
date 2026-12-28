import json
from datetime import date

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.structures.models import StructureColumn, StructureVersion
from apps.uploads.models import Load
from core.models import Category, Plant
from core.permissions import Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def category():
    return Category.objects.create(name="Micotoxinas", kind="CUMPLIMIENTO", frequency="MENSUAL")


def version(category, number, names, current=False):
    item = StructureVersion.objects.create(
        category=category, number=number, is_current=current, published_at=timezone.now()
    )
    columns = [
        ("FECHA muestreo", "FECHA", True, "FECHA_MUESTREO"),
        *((n, "TEXTO", False, "PLANTA" if n == "PLANTA" else None) for n in names),
    ]
    for order, (name, data_type, required, role) in enumerate(columns, start=1):
        StructureColumn.objects.create(
            version=item, name=name, order=order, data_type=data_type, required=required, role=role
        )
    return item


@pytest.fixture
def versions(category):
    return version(category, 1, ["PLANTA", "LOTE"]), version(category, 2, ["PLANTA", "GRANJA"], current=True)


def test_history_shows_loads_and_changes(client, admin, category, versions):
    plant = Plant.objects.create(name="Aves Bucay")
    Load.objects.create(
        plant_id=plant.pk,
        category_id=category.pk,
        period_start=date(2026, 11, 1),
        period_end=date(2026, 11, 30),
        user_id=admin.pk,
        structure_version_id=versions[0].pk,
        status="VALIDADA",
        created_at=timezone.now(),
    )
    client.force_login(admin)
    content = client.get(f"/estructuras/{category.pk}/").content.decode()
    assert "Historial de versiones" in content
    content = client.get(f"/estructuras/{category.pk}/versiones/1/").content.decode()
    assert "Aves Bucay" in content
    content = client.get(f"/estructuras/{category.pk}/versiones/2/").content.decode()
    assert "GRANJA" in content and "LOTE" in content


def test_activates_an_older_version(client, admin, category, versions):
    client.force_login(admin)
    response = client.post(f"/estructuras/{category.pk}/versiones/1/activar/")
    assert response.status_code == 302
    versions[0].refresh_from_db()
    versions[1].refresh_from_db()
    assert versions[0].is_current and not versions[1].is_current
    entry = AuditLog.objects.get(action="activar_estructura")
    assert json.loads(entry.new_value) == {"Versión": 1, "Reemplaza a": 2}


def test_deactivates_and_reactivates_the_structure(client, admin, category, versions):
    client.force_login(admin)
    client.post(f"/estructuras/{category.pk}/desactivar/")
    assert not StructureVersion.objects.filter(category=category, is_current=True).exists()
    content = client.get(f"/estructuras/{category.pk}/").content.decode()
    assert "está desactivada" in content
    client.post(f"/estructuras/{category.pk}/versiones/2/activar/")
    assert StructureVersion.objects.get(category=category, is_current=True).number == 2


def test_copies_an_older_version_into_a_draft(client, admin, category, versions):
    client.force_login(admin)
    response = client.post(f"/estructuras/{category.pk}/versiones/1/copiar/")
    assert response.url.endswith("/borrador/")
    draft = StructureVersion.objects.get(category=category, published_at__isnull=True)
    assert draft.number == 3
    assert list(draft.columns.order_by("order").values_list("name", flat=True)) == [
        "FECHA muestreo",
        "PLANTA",
        "LOTE",
    ]
    second = client.post(f"/estructuras/{category.pk}/versiones/2/copiar/")
    assert StructureVersion.objects.filter(category=category, published_at__isnull=True).count() == 1
    assert second.url.endswith("/versiones/2/")


def test_plant_user_cannot_change_versions(client, make_user, category, versions):
    client.force_login(make_user("planta@pronaca.com", Role.PLANT_USER))
    response = client.post(f"/estructuras/{category.pk}/versiones/1/activar/")
    assert response.status_code in (302, 403)
    versions[0].refresh_from_db()
    assert not versions[0].is_current
