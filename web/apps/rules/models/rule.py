# Reglas de validación por categoría (RF-04). Las tablas las crean los scripts
# de database/ y el servicio ELT lee la versión vigente para validar las cargas.
# Una versión sin fecha de publicación es un borrador.

from django.db import models

from core.models import Category


class Severity(models.TextChoices):
    ERROR = "ERROR", "Error (rechaza la fila)"
    WARNING = "ADVERTENCIA", "Advertencia (se carga y se informa)"


class RuleVersion(models.Model):
    class Status(models.TextChoices):
        DRAFT = "BORRADOR", "Borrador"
        CURRENT = "VIGENTE", "Vigente"
        PREVIOUS = "ANTERIOR", "Anterior"

    id = models.AutoField(primary_key=True, db_column="regla_version_id")
    category = models.ForeignKey(
        Category, on_delete=models.DO_NOTHING, db_column="categoria_id", related_name="rule_versions"
    )
    number = models.IntegerField("versión", db_column="version")
    is_current = models.BooleanField("vigente", default=False, db_column="vigente")
    notes = models.CharField(
        "descripción del cambio", max_length=300, null=True, blank=True, db_column="descripcion"
    )
    created_by = models.IntegerField("creada por", null=True, db_column="creado_por")
    created_at = models.DateTimeField("creada", auto_now_add=True, db_column="creado_en")
    published_by = models.IntegerField("publicada por", null=True, db_column="publicada_por")
    published_at = models.DateTimeField("publicada", null=True, db_column="publicada_en")

    class Meta:
        managed = False
        db_table = "[config].[regla_version]"
        verbose_name = "versión de reglas"
        verbose_name_plural = "versiones de reglas"
        ordering = ["category", "-number"]

    def __str__(self):
        return f"{self.category} reglas v{self.number}"

    @property
    def status(self) -> str:
        if self.published_at is None:
            return self.Status.DRAFT
        return self.Status.CURRENT if self.is_current else self.Status.PREVIOUS

    @property
    def is_draft(self) -> bool:
        return self.published_at is None


class Rule(models.Model):
    id = models.AutoField(primary_key=True, db_column="regla_id")
    version = models.ForeignKey(
        RuleVersion, on_delete=models.DO_NOTHING, db_column="regla_version_id", related_name="rules"
    )
    rule_type = models.CharField("tipo de regla", max_length=40, db_column="tipo")
    columns = models.JSONField("columnas", default=list, db_column="columnas")
    params = models.JSONField("parámetros", default=dict, db_column="parametros")
    severity = models.CharField(
        "severidad", max_length=12, choices=Severity.choices, default=Severity.ERROR, db_column="severidad"
    )
    message = models.CharField("mensaje para la planta", max_length=300, blank=True, db_column="mensaje")
    is_active = models.BooleanField("activa", default=True, db_column="activa")

    class Meta:
        managed = False
        db_table = "[config].[regla]"
        verbose_name = "regla"
        ordering = ["id"]

    def __str__(self):
        return f"{self.rule_type} {', '.join(self.columns)}"
