# Filas de cada carga (crudo.fila). Las escribe el servicio ELT; aquí solo se consultan.

from django.db import models

from .load import Load


class LoadRow(models.Model):
    id = models.BigAutoField(primary_key=True, db_column="fila_id")
    load = models.ForeignKey(Load, on_delete=models.DO_NOTHING, db_column="carga_id")
    number = models.IntegerField("número de fila", db_column="numero_fila")
    data = models.TextField("datos", db_column="datos")
    is_valid = models.BooleanField("válida", null=True, db_column="es_valida")
    sampled_on = models.DateField("fecha de muestreo", null=True, db_column="fecha_muestreo")
    is_current = models.BooleanField("vigente", default=True, db_column="vigente")

    class Meta:
        managed = False
        db_table = "[crudo].[fila]"
        verbose_name = "fila"
