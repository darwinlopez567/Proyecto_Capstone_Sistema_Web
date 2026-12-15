# Catálogos del esquema config que usan varios módulos. Las tablas las crean
# los scripts de database/, por eso Django no las administra.

from django.db import models


class Plant(models.Model):
    id = models.AutoField(primary_key=True, db_column="planta_id")
    name = models.CharField("nombre", max_length=100, db_column="nombre")
    is_active = models.BooleanField("activa", default=True, db_column="activo")

    class Meta:
        managed = False
        db_table = "[config].[planta]"
        verbose_name = "planta"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Category(models.Model):
    id = models.AutoField(primary_key=True, db_column="categoria_id")
    name = models.CharField("nombre", max_length=100, db_column="nombre")
    kind = models.CharField("tipo", max_length=15, default="CUMPLIMIENTO", db_column="tipo")
    is_active = models.BooleanField("activa", default=True, db_column="activo")

    class Meta:
        managed = False
        db_table = "[config].[categoria]"
        verbose_name = "categoría"
        ordering = ["name"]

    def __str__(self):
        return self.name


class PlantCategory(models.Model):
    pk = models.CompositePrimaryKey("plant", "category")
    plant = models.ForeignKey(Plant, on_delete=models.DO_NOTHING, db_column="planta_id")
    category = models.ForeignKey(Category, on_delete=models.DO_NOTHING, db_column="categoria_id")

    class Meta:
        managed = False
        db_table = "[config].[planta_categoria]"
