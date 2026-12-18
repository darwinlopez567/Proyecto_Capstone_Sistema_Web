# Tabla de límites de cada análisis, general o por producto. La usa la regla de
# coherencia del cumplimiento C/NC del servicio ELT.

from django.db import models

from apps.structures.models import Analysis


class Product(models.Model):
    id = models.AutoField(primary_key=True, db_column="producto_id")
    sap_code = models.CharField("código SAP", max_length=30, unique=True, db_column="codigo_sap")
    description = models.CharField("descripción", max_length=200, db_column="descripcion")
    is_active = models.BooleanField("activo", default=True, db_column="activo")

    class Meta:
        managed = False
        db_table = "[config].[producto]"
        verbose_name = "producto"
        ordering = ["sap_code"]

    def __str__(self):
        return f"{self.sap_code} · {self.description}"


class Limit(models.Model):
    id = models.AutoField(primary_key=True, db_column="limite_id")
    analysis = models.ForeignKey(
        Analysis, on_delete=models.DO_NOTHING, db_column="analisis_id", related_name="limits"
    )
    product = models.ForeignKey(
        Product, on_delete=models.DO_NOTHING, null=True, blank=True, db_column="producto_id"
    )
    minimum = models.DecimalField(
        "valor mínimo", max_digits=18, decimal_places=6, null=True, blank=True, db_column="valor_minimo"
    )
    maximum = models.DecimalField(
        "valor máximo", max_digits=18, decimal_places=6, null=True, blank=True, db_column="valor_maximo"
    )
    text = models.CharField("valor esperado", max_length=100, null=True, blank=True, db_column="valor_texto")
    unit = models.CharField("unidad", max_length=20, null=True, blank=True, db_column="unidad")
    valid_from = models.DateField("vigente desde", db_column="vigente_desde")
    valid_to = models.DateField("vigente hasta", null=True, blank=True, db_column="vigente_hasta")

    class Meta:
        managed = False
        db_table = "[config].[limite]"
        verbose_name = "límite"
        ordering = ["analysis__name", "product__sap_code", "-valid_from"]

    def __str__(self):
        return f"{self.analysis} {self.describe()}"

    def describe(self) -> str:
        unit = f" {self.unit}" if self.unit else ""
        if self.text:
            return f"«{self.text}»"
        if self.minimum is not None and self.maximum is not None:
            return f"entre {self.minimum.normalize():f} y {self.maximum.normalize():f}{unit}"
        if self.maximum is not None:
            return f"máximo {self.maximum.normalize():f}{unit}"
        return f"mínimo {self.minimum.normalize():f}{unit}"
