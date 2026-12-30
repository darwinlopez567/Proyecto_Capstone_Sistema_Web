# Archivos guardados en la base de datos: originales y de errores.

from django.db import models
from django.utils import timezone


class FileRecord(models.Model):
    id = models.AutoField(primary_key=True, db_column="archivo_id")
    name = models.CharField("nombre", max_length=255, db_column="nombre")
    content_type = models.CharField("tipo de contenido", max_length=100, db_column="tipo_contenido")
    size = models.BigIntegerField("tamaño en bytes", db_column="tamano_bytes")
    sha256 = models.CharField("huella SHA-256", max_length=64, db_column="hash_sha256")
    content = models.BinaryField("contenido", db_column="contenido")
    created_at = models.DateTimeField("creado", default=timezone.now, db_column="creado_en")

    # Al dejar de conservarse se vacía el contenido, pero queda el registro del archivo.
    removed_at = models.DateTimeField("contenido eliminado", null=True, db_column="eliminado_en")

    class Meta:
        managed = False
        db_table = "[crudo].[archivo]"
        verbose_name = "archivo"

    def __str__(self):
        return self.name
