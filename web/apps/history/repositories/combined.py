# Filas vigentes de una categoría, para armar su Excel combinado.

from collections.abc import Iterator
from datetime import date

from apps.structures.models import StructureColumn, StructureVersion
from apps.uploads.models import Load, LoadRow


class CombinedRepository:
    def rows(self, category_id: int, start: date | None = None, end: date | None = None):
        """Filas válidas y vigentes de todas las plantas, por fecha de muestreo."""
        rows = LoadRow.objects.filter(
            load__category_id=category_id, load__is_current=True, is_current=True, is_valid=True
        )
        if start:
            rows = rows.filter(sampled_on__gte=start)
        if end:
            rows = rows.filter(sampled_on__lte=end)
        return rows

    def data(self, rows) -> Iterator[str]:
        ordered = rows.order_by("sampled_on", "load_id", "number")
        return ordered.values_list("data", flat=True).iterator(chunk_size=2000)

    def structure(self, category_id: int) -> StructureVersion | None:
        return StructureVersion.objects.filter(category_id=category_id, is_current=True).first()

    def columns(self, category_id: int, current: StructureVersion | None) -> dict[str, str]:
        """Columnas y su tipo: las de la estructura vigente y al final las que solo tuvo una anterior."""
        loads = Load.objects.filter(category_id=category_id, is_current=True)
        used = set(loads.values_list("structure_version_id", flat=True)) - {None}
        versions = sorted(used - {current.pk} if current else used, reverse=True)
        versions = [current.pk, *versions] if current else versions
        columns = StructureColumn.objects.filter(version_id__in=versions).order_by("order")
        found: dict[int, list] = {}
        for version_id, name, data_type in columns.values_list("version_id", "name", "data_type"):
            found.setdefault(version_id, []).append((name, data_type))
        result: dict[str, str] = {}
        for version_id in versions:
            for name, data_type in found.get(version_id, []):
                result.setdefault(name, data_type)
        return result
