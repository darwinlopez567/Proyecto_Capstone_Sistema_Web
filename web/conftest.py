import pytest
from django.core.cache import cache

from core.permissions import Role

PASSWORD = "Calidad#2026"


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


@pytest.fixture
def make_user(django_user_model):
    def make(email="analista@pronaca.com", role=Role.PLANT_USER, **fields):
        fields.setdefault("must_change_password", False)
        plants = fields.pop("plants", [])
        user = django_user_model.objects.create_user(
            email=email, password=PASSWORD, first_name="Laura", last_name="Mora", role=role, **fields
        )
        user.plants.set(plants)
        return user

    return make


@pytest.fixture
def periods_open(db):
    """Un plazo de gracia muy largo, para probar con fechas fijas que ya pasaron."""
    from core.models import Parameter

    Parameter.objects.create(key="dias_gracia_entrega", value="3650")


@pytest.fixture
def user(make_user):
    return make_user()


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """Crea en SQLite las tablas que en SQL Server vienen de los scripts de database/."""
    from django.apps import apps
    from django.db import connection

    with django_db_blocker.unblock(), connection.schema_editor() as editor:
        for model in apps.get_models():
            if not model._meta.managed:
                editor.create_model(model)
