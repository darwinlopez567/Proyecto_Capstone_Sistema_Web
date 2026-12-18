# Cargas de archivos que registra el servicio ELT en crudo.carga. La tabla la
# crean los scripts de database/; aquí solo se consulta.

from django.db import models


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
    period_start = models.DateField("inicio del periodo", db_column="periodo_inicio")
    period_end = models.DateField("fin del periodo", db_column="periodo_fin")
    user_id = models.IntegerField("usuario", db_column="usuario_id")
    structure_version_id = models.IntegerField(
        "versión de estructura", null=True, db_column="estructura_version_id"
    )
    rule_version_id = models.IntegerField("versión de reglas", null=True, db_column="regla_version_id")
    status = models.CharField("estado", max_length=20, choices=Status.choices, db_column="estado")
    is_current = models.BooleanField("vigente", default=True, db_column="vigente")
    created_at = models.DateTimeField("fecha de carga", db_column="creado_en")

    class Meta:
        managed = False
        db_table = "[crudo].[carga]"
        verbose_name = "carga"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Carga {self.pk}"
