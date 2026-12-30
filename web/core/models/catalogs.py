# Catálogos del esquema config que usan varios módulos. Las tablas las crean
# los scripts de database/, por eso Django no las administra.

from django.db import models


class Business(models.Model):
    id = models.AutoField(primary_key=True, db_column="negocio_id")
    name = models.CharField("nombre", max_length=100, db_column="nombre")
    is_active = models.BooleanField("activo", default=True, db_column="activo")

    class Meta:
        managed = False
        db_table = "[config].[negocio]"
        verbose_name = "negocio"
        ordering = ["name"]

    def __str__(self):
        return self.name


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


class Line(models.Model):
    id = models.AutoField(primary_key=True, db_column="linea_id")
    name = models.CharField("nombre", max_length=100, db_column="nombre")
    is_active = models.BooleanField("activa", default=True, db_column="activo")

    class Meta:
        managed = False
        db_table = "[config].[linea]"
        verbose_name = "línea de producción"
        verbose_name_plural = "líneas de producción"
        ordering = ["name"]

    def __str__(self):
        return self.name


class SampleClass(models.Model):
    id = models.AutoField(primary_key=True, db_column="clase_muestra_id")
    name = models.CharField("nombre", max_length=25, db_column="nombre")
    is_active = models.BooleanField("activa", default=True, db_column="activo")

    class Meta:
        managed = False
        db_table = "[config].[clase_muestra]"
        verbose_name = "clase de muestra"
        verbose_name_plural = "clases de muestra"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Category(models.Model):
    class Kind(models.TextChoices):
        COMPLIANCE = "CUMPLIMIENTO", "Cumplimiento (C/NC)"
        INDICATOR = "INDICADOR", "Indicador"

    class Frequency(models.TextChoices):
        WEEKLY = "SEMANAL", "Semanal"
        MONTHLY = "MENSUAL", "Mensual"
        EVENTUAL = "EVENTUAL", "Cuando haya datos"

    class Weekday(models.IntegerChoices):
        MONDAY = 1, "Lunes"
        TUESDAY = 2, "Martes"
        WEDNESDAY = 3, "Miércoles"
        THURSDAY = 4, "Jueves"
        FRIDAY = 5, "Viernes"
        SATURDAY = 6, "Sábado"
        SUNDAY = 7, "Domingo"

    id = models.AutoField(primary_key=True, db_column="categoria_id")
    name = models.CharField("nombre", max_length=100, db_column="nombre")
    kind = models.CharField(
        "tipo", max_length=15, choices=Kind.choices, default=Kind.COMPLIANCE, db_column="tipo"
    )
    frequency = models.CharField(
        "frecuencia",
        max_length=10,
        choices=Frequency.choices,
        default=Frequency.WEEKLY,
        db_column="frecuencia",
    )
    deadline_day = models.PositiveSmallIntegerField(
        "día límite de entrega", choices=Weekday.choices, null=True, blank=True, db_column="dia_limite"
    )
    same_week = models.BooleanField(
        "el plazo vence en la misma semana", default=False, db_column="limite_misma_semana"
    )
    month_day = models.PositiveSmallIntegerField(
        "día límite del mes siguiente", null=True, blank=True, db_column="dia_limite_mes"
    )
    is_active = models.BooleanField("activa", default=True, db_column="activo")
    powerbi_view = models.CharField(
        "vista en Power BI", max_length=128, null=True, blank=True, db_column="vista_powerbi"
    )

    class Meta:
        managed = False
        db_table = "[config].[categoria]"
        verbose_name = "categoría"
        ordering = ["name"]

    def __str__(self):
        return self.name

    @property
    def delivery_rule(self):
        """Regla general de entrega; una planta puede tener otra (ver CatalogRepository.delivery_rules)."""
        from core.delivery_rules import DeliveryRule

        return DeliveryRule.of(self)


class PlantCategory(models.Model):
    """Categoría que entrega una planta. Si frequency está vacía se usa la regla general de la categoría."""

    pk = models.CompositePrimaryKey("plant", "category")
    plant = models.ForeignKey(Plant, on_delete=models.DO_NOTHING, db_column="planta_id")
    category = models.ForeignKey(Category, on_delete=models.DO_NOTHING, db_column="categoria_id")
    frequency = models.CharField(
        "frecuencia", max_length=10, choices=Category.Frequency.choices, null=True, db_column="frecuencia"
    )
    deadline_day = models.PositiveSmallIntegerField(
        "día límite de entrega", choices=Category.Weekday.choices, null=True, db_column="dia_limite"
    )
    same_week = models.BooleanField(
        "el plazo vence en la misma semana", default=False, db_column="limite_misma_semana"
    )
    month_day = models.PositiveSmallIntegerField(
        "día límite del mes siguiente", null=True, db_column="dia_limite_mes"
    )

    class Meta:
        managed = False
        db_table = "[config].[planta_categoria]"
