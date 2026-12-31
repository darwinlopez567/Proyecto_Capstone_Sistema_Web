# Resultados de laboratorio ya validados (depurado.hecho_resultado). Los escribe el servicio ELT.

from django.db import models


class Result(models.Model):
    id = models.BigAutoField(primary_key=True, db_column="resultado_id")
    load_id = models.IntegerField("carga", db_column="carga_id")
    row_number = models.IntegerField("fila del Excel", db_column="numero_fila")
    date_id = models.IntegerField("fecha de muestreo (AAAAMMDD)", db_column="fecha_id")
    business_id = models.IntegerField("negocio", null=True, db_column="negocio_id")
    plant_id = models.IntegerField("planta", db_column="planta_id")
    line_id = models.IntegerField("línea", null=True, db_column="linea_id")
    category_id = models.IntegerField("categoría", db_column="categoria_id")
    analysis_id = models.IntegerField("análisis", db_column="analisis_id")
    compliance = models.CharField("cumplimiento", max_length=2, db_column="cumplimiento")
    # 1 si cumple, 0 si no cumple y vacío si es N/A.
    score = models.PositiveSmallIntegerField("valor", null=True, db_column="cumplimiento_valor")
    verdict = models.CharField("dictamen final", max_length=2, null=True, db_column="dictamen_final")
    is_current = models.BooleanField("vigente", default=True, db_column="vigente")

    class Meta:
        managed = False
        db_table = "[depurado].[hecho_resultado]"
        verbose_name = "resultado"
