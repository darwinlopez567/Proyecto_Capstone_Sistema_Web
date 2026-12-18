import pytest
from django.utils import timezone

from apps.structures.models import Analysis, StructureColumn, StructureVersion
from core.models import Category
from core.permissions import Role

COLUMNS = [
    ("ID Micotoxinas", "TEXTO", True, "ID_MUESTRA"),
    ("F. INGRESO muestreo / solicitud", "FECHA", True, "FECHA_MUESTREO"),
    ("F. ANÁLISIS", "FECHA", False, "FECHA_ANALISIS"),
    ("CÓDIGO SAP", "TEXTO", False, "PRODUCTO_CODIGO"),
    ("AFLATOXINA (ppb)", "NUMERO", False, None),
    ("AFLATOXINA C/NC", "CNC", False, None),
    ("Dictamen Final C/NC", "CNC", True, "DICTAMEN_FINAL"),
    ("Observación", "TEXTO", False, None),
]


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def category():
    return Category.objects.create(
        name="Micotoxinas", kind="CUMPLIMIENTO", frequency="SEMANAL", deadline_day=5
    )


@pytest.fixture
def structure(category):
    version = StructureVersion.objects.create(
        category=category, number=1, is_current=True, published_at=timezone.now()
    )
    for order, (name, data_type, required, role) in enumerate(COLUMNS, start=1):
        StructureColumn.objects.create(
            version=version, name=name, order=order, data_type=data_type, required=required, role=role
        )
    return version


@pytest.fixture
def analysis(category, structure):
    return Analysis.objects.create(
        category=category,
        name="AFLATOXINA",
        unit="ppb",
        result_column="AFLATOXINA (ppb)",
        compliance_column="AFLATOXINA C/NC",
    )
