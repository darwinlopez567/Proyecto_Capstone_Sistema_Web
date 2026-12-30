from datetime import timedelta

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.uploads.models import Load, LoadRow
from apps.uploads.services.factory import retention_service
from core.models import FileRecord, Parameter, Plant
from core.permissions import Role

pytestmark = pytest.mark.django_db
Status = Load.Status
NOW = timezone.now()


@pytest.fixture
def add(make_load):
    """Carga ya terminada; cuanto más alto el orden, más reciente."""

    def make(order=0, **fields):
        fields.setdefault("processed_at", NOW + timedelta(hours=order))
        return make_load(with_file=False, **fields)

    return make


def kept():
    """Originales de alguna carga que todavía tienen contenido."""
    originals = Load.objects.values("original_file_id")
    files = FileRecord.objects.filter(pk__in=originals, removed_at__isnull=True)
    return set(files.values_list("pk", flat=True))


def files(*loads):
    return {load.original_file_id for load in loads}


def test_only_the_last_excel_of_each_user_plant_and_category_is_kept(add, make_user):
    other = make_user("otra@pronaca.com", Role.PLANT_USER)
    old, new, colleague = add(1), add(2), add(0, user_id=other.pk)
    LoadRow.objects.create(load=old, number=2, data="{}", is_valid=True)
    assert retention_service().usage().removable_files == 1
    assert retention_service().clean(NOW) == 1
    assert kept() == files(new, colleague)

    record = FileRecord.objects.get(pk=old.original_file_id)
    assert bytes(record.content) == b"" and record.name == "Agua S51.xlsx" and record.size == 8
    assert LoadRow.objects.filter(load=old).exists()
    assert AuditLog.objects.get(action="eliminar_original").new_value == "Agua S51.xlsx"
    assert retention_service().clean(NOW) == 0


def test_a_file_shared_by_plants_stays_while_one_of_them_needs_it(add):
    pifo = Plant.objects.create(name="Congelados Pifo")
    both = add(1)
    add(1, original_file_id=both.original_file_id, plant_id=pifo.pk)
    newer = add(2)
    assert retention_service().clean(NOW) == 0
    last = add(3, plant_id=pifo.pk)
    assert retention_service().clean(NOW) == 1
    assert kept() == files(newer, last)


@pytest.mark.parametrize("status", [Status.PENDING, Status.PROCESSING, Status.FAILED])
def test_unfinished_loads_keep_their_file(add, status):
    waiting, done = add(status=status, processed_at=None), add(2)
    assert retention_service().clean(NOW) == 0
    assert kept() == files(waiting, done)


def test_a_rejected_excel_does_not_replace_the_good_one(add):
    good, rejected = add(1), add(2, status=Status.NOT_RUN)
    assert retention_service().clean(NOW) == 0
    corrected = add(3)
    assert retention_service().clean(NOW) == 2
    assert kept() == files(corrected)
    assert good.original_file_id != rejected.original_file_id


def test_a_plant_missing_in_the_excel_does_not_keep_it(add):
    pifo = Plant.objects.create(name="Congelados Pifo")
    old = add(1)
    add(1, original_file_id=old.original_file_id, plant_id=pifo.pk, status=Status.NOT_RUN)
    new = add(2)
    assert retention_service().clean(NOW) == 1
    assert kept() == files(new)


def test_the_last_one_executed_wins_even_if_it_was_uploaded_first(add):
    first, second = add(5), add(1)
    retention_service().clean(NOW)
    assert kept() == files(first)
    assert second.pk > first.pk


def test_never_delete_option(add):
    Parameter.objects.create(key="conservar_solo_ultimo_excel", value="0")
    add(1), add(2)
    assert retention_service().clean(NOW) == 0
    assert len(kept()) == 2
