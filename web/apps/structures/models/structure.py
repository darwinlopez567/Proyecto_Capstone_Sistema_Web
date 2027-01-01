# Estructura que debe tener el Excel de cada categoría (RF-03). Las tablas las
# crean los scripts de database/ y las lee también el servicio ELT.
# Una versión sin fecha de publicación es un borrador; solo una versión por
# categoría está vigente y es la que usan las cargas y las reglas.

from django.db import models

from core.models import Category


class DataType(models.TextChoices):
    TEXT = "TEXTO", "Texto"
    NUMBER = "NUMERO", "Número"
    DATE = "FECHA", "Fecha"
    COMPLIANCE = "CNC", "Cumplimiento (C/NC)"


class ColumnRole(models.TextChoices):
    SAMPLE_ID = "ID_MUESTRA", "ID de la muestra"
    SAMPLE_CODE = "CODIGO_MUESTRA", "Código de muestra"
    SAMPLING_DATE = "FECHA_MUESTREO", "Fecha de muestreo"
    ANALYSIS_DATE = "FECHA_ANALISIS", "Fecha de análisis"
    BUSINESS = "NEGOCIO", "Negocio"
    PLANT = "PLANTA", "Planta"
    LINE = "LINEA", "Línea"
    PRODUCT_CODE = "PRODUCTO_CODIGO", "Código del producto"
    PRODUCT_DESCRIPTION = "PRODUCTO_DESCRIPCION", "Descripción del producto"
    SAMPLE_CLASS = "CLASE_MUESTRA", "Clase de muestra"
    LOT = "LOTE", "Lote"
    FINAL_VERDICT = "DICTAMEN_FINAL", "Dictamen final"


class StructureVersion(models.Model):
    class Status(models.TextChoices):
        DRAFT = "BORRADOR", "Borrador"
        CURRENT = "VIGENTE", "Vigente"
        PREVIOUS = "ANTERIOR", "Anterior"

    id = models.AutoField(primary_key=True, db_column="estructura_version_id")
    category = models.ForeignKey(
        Category, on_delete=models.DO_NOTHING, db_column="categoria_id", related_name="structure_versions"
    )
    number = models.IntegerField("versión", db_column="version")
    is_current = models.BooleanField("vigente", default=False, db_column="vigente")
    sheet_name = models.CharField(
        "hoja del Excel", max_length=100, null=True, blank=True, db_column="nombre_hoja"
    )
    header_row = models.PositiveIntegerField("fila de encabezados", default=1, db_column="fila_encabezado")
    notes = models.CharField(
        "descripción del cambio", max_length=300, null=True, blank=True, db_column="descripcion"
    )
    created_by = models.IntegerField("creada por", null=True, db_column="creado_por")
    created_at = models.DateTimeField("creada", auto_now_add=True, db_column="creado_en")
    published_by = models.IntegerField("publicada por", null=True, db_column="publicada_por")
    published_at = models.DateTimeField("publicada", null=True, db_column="publicada_en")

    class Meta:
        managed = False
        db_table = "[config].[estructura_version]"
        verbose_name = "versión de estructura"
        verbose_name_plural = "versiones de estructura"
        ordering = ["category", "-number"]

    def __str__(self):
        return f"{self.category} v{self.number}"

    @property
    def status(self) -> str:
        if self.published_at is None:
            return self.Status.DRAFT
        return self.Status.CURRENT if self.is_current else self.Status.PREVIOUS

    @property
    def is_draft(self) -> bool:
        return self.published_at is None


class StructureColumn(models.Model):
    id = models.AutoField(primary_key=True, db_column="estructura_columna_id")
    version = models.ForeignKey(
        StructureVersion,
        on_delete=models.DO_NOTHING,
        db_column="estructura_version_id",
        related_name="columns",
    )
    name = models.CharField("nombre en el Excel", max_length=150, db_column="nombre")
    order = models.IntegerField("orden", db_column="orden")
    data_type = models.CharField(
        "tipo de dato", max_length=10, choices=DataType.choices, db_column="tipo_dato"
    )
    required = models.BooleanField("obligatoria", default=False, db_column="obligatoria")
    role = models.CharField(
        "rol", max_length=30, choices=ColumnRole.choices, null=True, blank=True, db_column="rol"
    )
    powerbi_name = models.CharField(
        "campo SQL", max_length=128, null=True, blank=True, db_column="nombre_powerbi"
    )

    class Meta:
        managed = False
        db_table = "[config].[estructura_columna]"
        verbose_name = "columna"
        ordering = ["order"]

    def __str__(self):
        return self.name


class Analysis(models.Model):
    id = models.AutoField(primary_key=True, db_column="analisis_id")
    category = models.ForeignKey(
        Category, on_delete=models.DO_NOTHING, db_column="categoria_id", related_name="analyses"
    )
    name = models.CharField("nombre", max_length=100, db_column="nombre")
    unit = models.CharField("unidad", max_length=20, null=True, blank=True, db_column="unidad")
    result_column = models.CharField(
        "columna del resultado", max_length=150, null=True, blank=True, db_column="columna_resultado"
    )
    compliance_column = models.CharField(
        "columna de cumplimiento (C/NC)",
        max_length=150,
        null=True,
        blank=True,
        db_column="columna_cumplimiento",
    )
    is_active = models.BooleanField("activo", default=True, db_column="activo")
    is_pathogen = models.BooleanField("es patógeno", default=False, db_column="es_patogeno")

    class Meta:
        managed = False
        db_table = "[config].[analisis]"
        verbose_name = "análisis"
        verbose_name_plural = "análisis"
        ordering = ["id"]

    def __str__(self):
        return self.name
