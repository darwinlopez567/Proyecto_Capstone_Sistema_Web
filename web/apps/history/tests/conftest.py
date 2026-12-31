# Datos comunes de las pruebas del histórico y del Excel combinado.

from datetime import date

import pytest

from apps.uploads.models import Load
from core.infrastructure import DatabaseFileStorage
from core.models import Category, Plant
from core.permissions import Role

CONTENT = b"contenido original del excel"


@pytest.fixture
def catalog():
    return {
        "puembo": Plant.objects.create(name="ABA Puembo"),
        "pifo": Plant.objects.create(name="Congelados Pifo"),
        "antibiotics": Category.objects.create(name="Antibióticos"),
        "water": Category.objects.create(name="Agua"),
    }


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def analyst(make_user, catalog):
    user = make_user("planta@pronaca.com", plants=[catalog["puembo"]])
    user.categories.set([catalog["antibiotics"]])
    return user


@pytest.fixture
def make_load(catalog, analyst):
    def make(plant="puembo", category="antibiotics", name="Datos.xlsx", file_id=None, **fields):
        file_id = file_id or DatabaseFileStorage().save(name, CONTENT, "application/vnd.ms-excel")
        defaults = {
            "user_id": analyst.pk,
            "period_start": date(2026, 12, 7),
            "period_end": date(2026, 12, 13),
            "status": Load.Status.VALID,
            "is_current": True,
        }
        return Load.objects.create(
            plant_id=catalog[plant].pk,
            category_id=catalog[category].pk,
            original_file_id=file_id,
            **defaults | fields,
        )

    return make
