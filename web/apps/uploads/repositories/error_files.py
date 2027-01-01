# Archivos de errores que generó cada carga y el detalle de sus filas (HU-18).

from datetime import datetime

from django.db.models import BooleanField, Case, Count, Exists, OuterRef, Q, QuerySet, When

from apps.uploads.models import Load, LoadError
from core.models import FileRecord, OutboxAttachment, OutboxEmail
from core.permissions import Role

PROCESSED = (Load.Status.VALID, Load.Status.WITH_ERRORS)
PENDING, DOWNLOADED, EMAILED, CORRECTED = "sin_descargar", "descargado", "enviado", "corregido"
FOLLOW_UP_FILTERS = {
    PENDING: Q(corrected=False, errors_downloaded_at__isnull=True, emailed=False),
    DOWNLOADED: Q(corrected=False, errors_downloaded_at__isnull=False),
    EMAILED: Q(corrected=False, errors_downloaded_at__isnull=True, emailed=True),
    CORRECTED: Q(corrected=True),
}


def _is_corrected() -> Case:
    """Otra carga ya la reemplazó o, si no se guardó nada, otra cubrió después las mismas fechas."""
    later = Load.objects.filter(
        plant_id=OuterRef("plant_id"),
        category_id=OuterRef("category_id"),
        pk__gt=OuterRef("pk"),
        status__in=PROCESSED,
        period_start__lte=OuterRef("period_start"),
        period_end__gte=OuterRef("period_end"),
    ).order_by()
    replaced = Q(status__in=PROCESSED, is_current=False)
    return Case(
        When(replaced, then=True),
        When(Q(status=Load.Status.NOT_RUN) & Exists(later), then=True),
        default=False,
        output_field=BooleanField(),
    )


class ErrorFileRepository:
    def all(self) -> QuerySet[Load]:
        loads = Load.objects.filter(error_file_id__isnull=False)
        sent = OutboxAttachment.objects.filter(
            file_id=OuterRef("error_file_id"), email__status=OutboxEmail.Status.SENT
        )
        loads = loads.annotate(corrected=_is_corrected(), emailed=Exists(sent))
        return loads.order_by("-processed_at", "-id")

    def visible_to(self, user) -> QuerySet[Load]:
        """Cada usuario ve los archivos de sus ejecuciones; el administrador, todos."""
        if user.role == Role.ADMIN:
            return self.all()
        loads = self.all().filter(user_id=user.pk)
        plants = user.allowed_plant_ids()
        return loads if plants is None else loads.filter(plant_id__in=plants)

    def search(self, user, text="", plant=None, category=None, follow_up="") -> QuerySet[Load]:
        loads = self.visible_to(user)
        if text:
            files = FileRecord.objects.filter(name__icontains=text).values("pk")
            loads = loads.filter(original_file_id__in=files)
        if plant:
            loads = loads.filter(plant_id=plant.pk)
        if category:
            loads = loads.filter(category_id=category.pk)
        if follow_up:
            loads = loads.filter(FOLLOW_UP_FILTERS[follow_up])
        return loads

    def awaiting_email(self) -> list[Load]:
        """Con errores por corregir, sin descargar y sin un correo ya preparado.

        Un reproceso puede marcar errores en cargas de hace años: esas no se envían solas.
        """
        loads = self.all().filter(
            corrected=False,
            errors_downloaded_at__isnull=True,
            rejected_rows__gt=0,
            processed_at__isnull=False,
            reprocessed_at__isnull=True,
        )
        queued = OutboxAttachment.objects.values("file_id")
        return list(loads.exclude(error_file_id__in=queued).order_by("original_file_id", "id"))

    def names(self, file_ids: set[int]) -> dict[int, str]:
        return dict(FileRecord.objects.filter(pk__in=file_ids).values_list("pk", "name"))

    def mark_downloaded(self, load_id: int, moment: datetime) -> None:
        """Guarda la primera descarga; las siguientes no la cambian."""
        Load.objects.filter(pk=load_id, errors_downloaded_at__isnull=True).update(errors_downloaded_at=moment)

    def errors(self, load_id: int, severity="", column="") -> QuerySet[LoadError]:
        errors = LoadError.objects.filter(load_id=load_id).order_by("row_number", "column", "id")
        if severity:
            errors = errors.filter(severity=severity)
        if column:
            errors = errors.filter(column=column)
        return errors

    def columns(self, load_id: int) -> list[str]:
        """Columnas del Excel que tienen algún error o advertencia."""
        columns = LoadError.objects.filter(load_id=load_id, column__isnull=False).order_by("column")
        return list(columns.values_list("column", flat=True).distinct())

    def most_frequent(self, load_id: int, limit: int = 5) -> list[dict]:
        """Problemas que más se repiten, para corregir primero lo que afecta a más filas."""
        groups = LoadError.objects.filter(load_id=load_id).order_by().values("column", "reason", "severity")
        return list(groups.annotate(total=Count("id")).order_by("-total", "column", "reason")[:limit])
