# Consulta de todas las cargas, limitada a las plantas y categorías del usuario.

from django.db.models import Q

from apps.rules.models import RuleVersion
from apps.structures.models import StructureVersion
from apps.uploads.models import Load
from core.models import FileRecord
from core.permissions import Role

PROCESSED = (Load.Status.VALID, Load.Status.WITH_ERRORS)
WAITING = (Load.Status.PENDING, Load.Status.PROCESSING)
WITHOUT_EFFECT = (Load.Status.FAILED, Load.Status.NOT_RUN)

VALIDITY_FILTERS = {
    "vigente": Q(status__in=PROCESSED, is_current=True),
    "reemplazada": Q(status__in=PROCESSED, is_current=False),
    "en_espera": Q(status__in=WAITING),
    "sin_efecto": Q(status__in=WITHOUT_EFFECT),
}


class LoadHistoryRepository:
    def visible_to(self, user):
        loads = Load.objects.order_by("-created_at", "-id")
        plants = user.allowed_plant_ids()
        if plants is not None:
            loads = loads.filter(plant_id__in=plants)
        if user.role == Role.PLANT_USER:
            loads = loads.filter(category_id__in=user.categories.values("pk"))
        return loads

    def search(self, user, text="", plant=None, category=None, validity="", date_from=None, date_to=None):
        loads = self.visible_to(user)
        if text:
            files = FileRecord.objects.filter(name__icontains=text).values("pk")
            loads = loads.filter(original_file_id__in=files)
        if plant:
            loads = loads.filter(plant_id=plant.pk)
        if category:
            loads = loads.filter(category_id=category.pk)
        if validity:
            loads = loads.filter(VALIDITY_FILTERS[validity])
        if date_from:
            loads = loads.filter(created_at__date__gte=date_from)
        if date_to:
            loads = loads.filter(created_at__date__lte=date_to)
        return loads

    def files_with_hidden_loads(self, user, file_ids: set[int]) -> set[int]:
        """Archivos que también se cargaron para plantas o categorías que el usuario no puede ver."""
        loads = Load.objects.filter(original_file_id__in=file_ids)
        hidden = loads.exclude(pk__in=self.visible_to(user).order_by().values("pk"))
        return set(hidden.values_list("original_file_id", flat=True))

    def processed_files(self, file_ids: set[int]) -> set[int]:
        """Archivos de los que se guardaron datos de al menos una planta."""
        loads = Load.objects.filter(original_file_id__in=file_ids, status__in=PROCESSED)
        return set(loads.values_list("original_file_id", flat=True))

    def files(self, file_ids: set[int]) -> dict[int, FileRecord]:
        return FileRecord.objects.defer("content").in_bulk(file_ids)

    def structure_numbers(self, ids: set[int]) -> dict[int, int]:
        return dict(StructureVersion.objects.filter(pk__in=ids).values_list("pk", "number"))

    def rule_numbers(self, ids: set[int]) -> dict[int, int]:
        return dict(RuleVersion.objects.filter(pk__in=ids).values_list("pk", "number"))
