# Cargas de archivos (crudo.carga). El sistema web las registra como pendientes
# y el servicio ELT las procesa. La tabla la crean los scripts de database/.

from django.db import models
from django.utils import timezone


class Load(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDIENTE", "Pendiente"
        PROCESSING = "PROCESANDO", "Procesando"
        VALID = "VALIDADA", "Validada"
        WITH_ERRORS = "CON_ERRORES", "Con errores"
        FAILED = "FALLIDA", "Fallida"
        NOT_RUN = "NO_EJECUTADA", "No ejecutada"

    id = models.AutoField(primary_key=True, db_column="carga_id")
    plant_id = models.IntegerField("planta", db_column="planta_id")
    category_id = models.IntegerField("categoría", db_column="categoria_id")
    period_start = models.DateField("inicio del periodo", null=True, db_column="periodo_inicio")
    period_end = models.DateField("fin del periodo", null=True, db_column="periodo_fin")
    user_id = models.IntegerField("usuario", db_column="usuario_id")
    is_historic = models.BooleanField("todo el archivo", default=False, db_column="historico")
    original_file_id = models.IntegerField("archivo original", null=True, db_column="archivo_original_id")
    structure_version_id = models.IntegerField(
        "versión de estructura", null=True, db_column="estructura_version_id"
    )
    rule_version_id = models.IntegerField("versión de reglas", null=True, db_column="regla_version_id")
    status = models.CharField("estado", max_length=20, choices=Status.choices, db_column="estado")
    is_current = models.BooleanField("vigente", default=True, db_column="vigente")
    total_rows = models.IntegerField("total de filas", null=True, db_column="total_filas")
    valid_rows = models.IntegerField("filas válidas", null=True, db_column="filas_validas")
    created_at = models.DateTimeField("fecha de carga", default=timezone.now, db_column="creado_en")
    rejected_rows = models.IntegerField("filas con errores", null=True, db_column="filas_rechazadas")
    warning_rows = models.IntegerField("filas con advertencia", null=True, db_column="filas_con_advertencia")
    progress = models.PositiveSmallIntegerField("avance", default=0, db_column="avance")
    message = models.CharField("mensaje", max_length=1000, null=True, db_column="mensaje")
    started_at = models.DateTimeField("inicio de la ejecución", null=True, db_column="iniciado_en")
    processed_at = models.DateTimeField("fecha de ejecución", null=True, db_column="procesado_en")

    reprocessed_at = models.DateTimeField("fecha de reproceso", null=True, db_column="reprocesado_en")
    error_file_id = models.IntegerField("archivo de errores", null=True, db_column="archivo_errores_id")
    errors_downloaded_at = models.DateTimeField(
        "descarga de errores", null=True, db_column="errores_descargados_en"
    )

    class Meta:
        managed = False
        db_table = "[crudo].[carga]"
        verbose_name = "carga"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Carga {self.pk}"

    @property
    def is_processed(self) -> bool:
        """Terminó y sus filas válidas quedaron guardadas."""
        return self.status in (self.Status.VALID, self.Status.WITH_ERRORS)

    @property
    def period_text(self) -> str:
        if self.is_historic:
            return "Todo el archivo (histórico)"
        return f"{self.period_start:%d/%m/%Y} al {self.period_end:%d/%m/%Y}"
