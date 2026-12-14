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
        return django_user_model.objects.create_user(
            email=email, password=PASSWORD, first_name="Laura", last_name="Mora", role=role, **fields
        )

    return make


@pytest.fixture
def user(make_user):
    return make_user()
