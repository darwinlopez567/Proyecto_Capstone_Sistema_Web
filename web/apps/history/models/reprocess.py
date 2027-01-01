# Reproceso de los datos guardados con otra versión de reglas (HU-22). El sistema web lo registra y el
# servicio ELT lo compara y lo aplica. Las tablas las crean los scripts de database/.

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.rules.models import RuleVersion
from apps.uploads.models import Load
from core.models import Category


class Reprocess(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDIENTE", "En espera"
        COMPARING = "COMPARANDO", "Comparando"
        COMPARED = "COMPARADO", "Por decidir"
        APPLYING = "APLICANDO", "Aplicando"
        APPLIED = "APLICADO", "Aplicado"
        DISCARDED = "DESCARTADO", "Descartado"
        FAILED = "FALLIDO", "No terminó"

    id = models.AutoField(primary_key=True, db_column="reproceso_id")
    category = models.ForeignKey(Category, on_delete=models.DO_NOTHING, db_column="categoria_id")
    rule_version = models.ForeignKey(RuleVersion, on_delete=models.DO_NOTHING, db_column="regla_version_id")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.DO_NOTHING,
        db_column="usuario_id",
        db_constraint=False,
        related_name="+",
    )
    status = models.CharField(
        "estado", max_length=20, choices=Status.choices, default=Status.PENDING, db_column="estado"
    )
    progress = models.PositiveSmallIntegerField("avance", default=0, db_column="avance")
    message = models.CharField("mensaje", max_length=500, null=True, db_column="mensaje")
    created_at = models.DateTimeField("fecha de registro", default=timezone.now, db_column="creado_en")
    compared_at = models.DateTimeField("fecha de comparación", null=True, db_column="comparado_en")
    applied_at = models.DateTimeField("fecha de aplicación", null=True, db_column="aplicado_en")

    class Meta:
        managed = False
        db_table = "[crudo].[reproceso]"
        verbose_name = "reproceso"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["category"],
                condition=models.Q(status__in=("PENDIENTE", "COMPARANDO", "COMPARADO", "APLICANDO")),
                name="UX_reproceso_abierto",
            )
        ]

    def __str__(self):
        return f"{self.category} con las reglas v{self.rule_version.number}"

    @property
    def is_running(self) -> bool:
        return self.status in RUNNING

    @property
    def is_compared(self) -> bool:
        """Espera que el administrador lo aplique o lo descarte."""
        return self.status == self.Status.COMPARED

    @property
    def is_applied(self) -> bool:
        return self.status == self.Status.APPLIED

    @property
    def tone(self) -> str:
        return TONES[self.status]


Status = Reprocess.Status
RUNNING = (Status.PENDING, Status.COMPARING, Status.APPLYING)
TONES = {
    Status.PENDING: "blue",
    Status.COMPARING: "blue",
    Status.COMPARED: "amber",
    Status.APPLYING: "blue",
    Status.APPLIED: "green",
    Status.DISCARDED: "gray",
    Status.FAILED: "red",
}


class ReprocessLoad(models.Model):
    """Resultado de una carga antes y después."""

    id = models.AutoField(primary_key=True, db_column="reproceso_carga_id")
    reprocess = models.ForeignKey(
        Reprocess, on_delete=models.DO_NOTHING, db_column="reproceso_id", related_name="loads"
    )
    load = models.ForeignKey(Load, on_delete=models.DO_NOTHING, db_column="carga_id", related_name="+")
    previous_rule_version_id = models.IntegerField(
        "reglas anteriores", null=True, db_column="regla_version_anterior_id"
    )
    rows = models.IntegerField("filas", db_column="filas")
    valid_before = models.IntegerField("válidas antes", db_column="validas_antes")
    valid_after = models.IntegerField("válidas después", db_column="validas_despues")
    warnings_before = models.IntegerField("advertencias antes", db_column="advertencias_antes")
    warnings_after = models.IntegerField("advertencias después", db_column="advertencias_despues")
    rejected = models.IntegerField("se rechazan", db_column="rechazadas_nuevas")
    recovered = models.IntegerField("se recuperan", db_column="recuperadas")

    class Meta:
        managed = False
        db_table = "[crudo].[reproceso_carga]"
        verbose_name = "carga reprocesada"


class ReprocessProblem(models.Model):
    """Filas rechazadas por una columna y un tipo de regla, antes y después."""

    id = models.AutoField(primary_key=True, db_column="reproceso_motivo_id")
    reprocess = models.ForeignKey(
        Reprocess, on_delete=models.DO_NOTHING, db_column="reproceso_id", related_name="problems"
    )
    column = models.CharField("columna", max_length=150, null=True, db_column="columna")
    rule_type = models.CharField("tipo de regla", max_length=40, null=True, db_column="tipo_regla")
    rows_before = models.IntegerField("filas antes", db_column="filas_antes")
    rows_after = models.IntegerField("filas después", db_column="filas_despues")

    class Meta:
        managed = False
        db_table = "[crudo].[reproceso_motivo]"
        verbose_name = "motivo de rechazo"


class ReprocessRow(models.Model):
    """Fila que cambia de resultado."""

    id = models.BigAutoField(primary_key=True, db_column="reproceso_fila_id")
    reprocess = models.ForeignKey(
        Reprocess, on_delete=models.DO_NOTHING, db_column="reproceso_id", related_name="rows"
    )
    load = models.ForeignKey(Load, on_delete=models.DO_NOTHING, db_column="carga_id", related_name="+")
    number = models.IntegerField("número de fila", db_column="numero_fila")
    was_valid = models.BooleanField("era válida", db_column="valida_antes")
    reason = models.CharField("motivo", max_length=1000, db_column="motivo")

    class Meta:
        managed = False
        db_table = "[crudo].[reproceso_fila]"
        verbose_name = "fila que cambia"
