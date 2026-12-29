# Periodos en los que una planta declaró que no tuvo datos de una categoría (HU-19).
# La tabla la crean los scripts de database/.

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import Category, Plant


class NoDataPeriod(models.Model):
    id = models.AutoField(primary_key=True, db_column="declaracion_id")
    plant = models.ForeignKey(Plant, on_delete=models.DO_NOTHING, db_column="planta_id")
    category = models.ForeignKey(Category, on_delete=models.DO_NOTHING, db_column="categoria_id")
    period_start = models.DateField("inicio del periodo", db_column="periodo_inicio")
    period_end = models.DateField("fin del periodo", db_column="periodo_fin")
    reason = models.CharField("motivo", max_length=500, db_column="motivo")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.DO_NOTHING,
        db_column="usuario_id",
        db_constraint=False,
        related_name="+",
    )
    created_at = models.DateTimeField("fecha de registro", default=timezone.now, db_column="creado_en")
    cancelled_at = models.DateTimeField("fecha de anulación", null=True, db_column="anulado_en")
    cancelled_by_id = models.IntegerField("anulado por", null=True, db_column="anulado_por")

    class Meta:
        managed = False
        db_table = "[crudo].[periodo_sin_datos]"
        verbose_name = "periodo sin datos"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["plant", "category", "period_start", "period_end"],
                condition=models.Q(cancelled_at__isnull=True),
                name="UX_sin_datos_vigente",
            )
        ]

    def __str__(self):
        return f"{self.plant} · {self.category} · {self.period_text}"

    @property
    def period_text(self) -> str:
        return f"{self.period_start:%d/%m/%Y} al {self.period_end:%d/%m/%Y}"
