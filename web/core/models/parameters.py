# Parámetros del sistema (config.parametro). La tabla la crean los scripts de database/.

from django.db import models


class Parameter(models.Model):
    key = models.CharField("clave", max_length=60, primary_key=True, db_column="clave")
    value = models.CharField("valor", max_length=500, db_column="valor")
    description = models.CharField("descripción", max_length=300, null=True, db_column="descripcion")

    class Meta:
        managed = False
        db_table = "[config].[parametro]"
        verbose_name = "parámetro"

    def __str__(self):
        return self.key
