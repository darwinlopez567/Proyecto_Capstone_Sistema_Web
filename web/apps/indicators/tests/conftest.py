from datetime import date, datetime, timedelta

import pytest
from django.utils import timezone

from apps.indicators.models import Result
from apps.structures.models import Analysis
from apps.uploads.models import Load, LoadError, LoadRow
from core.models import Business, Category, Line, Plant, PlantCategory
from core.permissions import Role

WEEK = date(2026, 12, 14)


def moment(day: date, hour: int = 9) -> datetime:
    return timezone.make_aware(datetime(day.year, day.month, day.day, hour))


@pytest.fixture
def plants(db):
    return [Plant.objects.create(name=name) for name in ("ABA Puembo", "Aves Bucay")]


@pytest.fixture
def categories(plants):
    """Dos categorías semanales que vencen el viernes de la semana siguiente y un índice."""
    items = [Category.objects.create(name=name) for name in ("Antibióticos", "Microbiología")]
    Category.objects.create(name="Índices de calidad", kind=Category.Kind.INDICATOR)
    for plant in plants:
        PlantCategory.objects.create(plant=plant, category=items[0])
    return items


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def manager(make_user, plants):
    return make_user("gerente@pronaca.com", Role.PLANT_MANAGER, plants=plants[:1])


@pytest.fixture
def add_load(plants, categories):
    """Carga ejecutada; guarda una fila válida por cada día del periodo."""

    def add(created: date, *, total=10, rejected=0, start=WEEK, plant=0, category=0, days=7, **fields):
        end = start + timedelta(days=days - 1)
        valid = total - rejected
        load = Load.objects.create(
            plant_id=plants[plant].pk,
            category_id=categories[category].pk,
            user_id=1,
            original_file_id=Load.objects.count() + 1,
            period_start=start,
            period_end=end,
            status=Load.Status.WITH_ERRORS if rejected else Load.Status.VALID,
            total_rows=total,
            valid_rows=valid,
            rejected_rows=rejected,
            created_at=moment(created),
            started_at=moment(created),
            processed_at=moment(created) + timedelta(seconds=90),
            **fields,
        )
        for offset in range(min(valid, days)):
            LoadRow.objects.create(
                load=load, number=offset, data="{}", is_valid=True, sampled_on=start + timedelta(days=offset)
            )
        for row in range(rejected):
            LoadError.objects.create(
                load_id=load.pk, row_number=row, severity="ERROR", reason=f"La columna '{row}' está vacía"
            )
        return load

    return add


@pytest.fixture
def lab(plants, categories):
    """Análisis, negocio, línea y una función que guarda los resultados de una muestra."""
    names = {"Tilosina": 0, "Penicilina": 0, "Salmonella spp.": 1, "Mohos": 1}
    analyses = {
        name: Analysis.objects.create(
            category=categories[position], name=name, is_pathogen=name.startswith("Salmonella")
        )
        for name, position in names.items()
    }
    business = Business.objects.create(name="Consumo Ecuador")
    line = Line.objects.create(name="Aves")

    def sample(row, day: int, results: dict[str, str], *, plant=0, verdict=None, **fields):
        for name, compliance in results.items():
            Result.objects.create(
                load_id=1,
                row_number=row,
                date_id=day,
                plant_id=plants[plant].pk,
                category_id=analyses[name].category_id,
                analysis_id=analyses[name].pk,
                compliance=compliance,
                score={"C": 1, "NC": 0}.get(compliance),
                verdict=verdict or ("NC" if "NC" in results.values() else "C"),
                **{"business_id": business.pk, "line_id": line.pk} | fields,
            )

    sample.analyses = analyses
    return sample
