# Datos comunes de las pruebas de archivos con errores y de su correo.

from datetime import date

import pytest

from apps.uploads.models import Load, LoadError
from core.infrastructure import DatabaseFileStorage
from core.models import Category, Plant
from core.permissions import Role

CONTENT = b"excel de errores"


@pytest.fixture
def plant():
    return Plant.objects.create(name="ABA Puembo")


@pytest.fixture
def category():
    return Category.objects.create(name="Agua")


@pytest.fixture
def owner(make_user, plant):
    return make_user("planta@pronaca.com", plants=[plant])


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def make_load(owner, plant, category):
    """Carga con dos filas con error y una con advertencia."""

    def make(with_file=True, **fields):
        storage = DatabaseFileStorage()
        defaults = {
            "plant_id": plant.pk,
            "category_id": category.pk,
            "user_id": owner.pk,
            "original_file_id": storage.save("Agua S51.xlsx", b"original", "application/vnd.ms-excel"),
            "error_file_id": storage.save("Errores.xlsx", CONTENT, "application/x") if with_file else None,
            "period_start": date(2026, 12, 14),
            "period_end": date(2026, 12, 20),
            "status": Load.Status.WITH_ERRORS,
            "is_current": True,
            "total_rows": 10,
            "valid_rows": 8,
            "rejected_rows": 2,
            "warning_rows": 1,
        }
        load = Load.objects.create(**defaults | fields)
        rows = [
            (7, "pH", "ERROR", "abc", "No es un número", "Escriba solo el número"),
            (3, "pH", "ERROR", None, "Falta el dato", "Complete la celda"),
            (5, "Cloro", "ADVERTENCIA", "C ", "Tiene espacios de más", "Quite los espacios"),
        ]
        for row, column, severity, value, reason, correction in rows if with_file else []:
            LoadError.objects.create(
                load_id=load.pk,
                row_number=row,
                column=column,
                severity=severity,
                value=value,
                reason=reason,
                correction=correction,
            )
        return load

    return make
