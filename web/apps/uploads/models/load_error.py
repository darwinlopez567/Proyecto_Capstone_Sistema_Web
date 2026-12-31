# Errores y advertencias que el ELT encontró en cada fila (crudo.error_validacion).

from django.db import models


class LoadError(models.Model):
    class Severity(models.TextChoices):
        ERROR = "ERROR", "Error"
        WARNING = "ADVERTENCIA", "Advertencia"

    id = models.BigAutoField(primary_key=True, db_column="error_id")
    load_id = models.IntegerField("carga", db_column="carga_id")
    row_number = models.IntegerField("fila", null=True, db_column="numero_fila")
    column = models.CharField("columna", max_length=150, null=True, db_column="columna")
    rule_id = models.IntegerField("regla", null=True, db_column="regla_id")
    severity = models.CharField("severidad", max_length=12, choices=Severity.choices, db_column="severidad")
    value = models.CharField("valor", max_length=500, null=True, db_column="valor")
    reason = models.CharField("motivo", max_length=500, db_column="motivo")
    correction = models.CharField("corrección", max_length=500, null=True, db_column="correccion")

    class Meta:
        managed = False
        db_table = "[crudo].[error_validacion]"
        verbose_name = "error de validación"

    def __str__(self):
        return f"Fila {self.row_number}: {self.reason}"

    @property
    def is_error(self) -> bool:
        return self.severity == self.Severity.ERROR
