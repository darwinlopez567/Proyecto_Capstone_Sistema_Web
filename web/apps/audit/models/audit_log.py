# Registro de la bitácora. La tabla auditoria.bitacora la crean los scripts de
# database/ y tiene un trigger que impide modificar o borrar filas.

from django.db import models
from django.utils import timezone

from core.modules import Module


class AuditLog(models.Model):
    id = models.BigAutoField(primary_key=True, db_column="bitacora_id")
    created_at = models.DateTimeField("fecha", default=timezone.now, db_column="fecha")
    user_id = models.IntegerField("usuario", null=True, db_column="usuario_id")
    user_email = models.CharField("correo", max_length=254, null=True, db_column="usuario_correo")
    module = models.CharField("módulo", max_length=40, db_column="modulo")
    action = models.CharField("acción", max_length=60, db_column="accion")
    entity = models.CharField("elemento", max_length=60, db_column="entidad")
    entity_id = models.CharField("id del elemento", max_length=60, null=True, db_column="entidad_id")
    old_value = models.TextField("valor anterior", null=True, db_column="valor_anterior")
    new_value = models.TextField("valor nuevo", null=True, db_column="valor_nuevo")
    ip_address = models.CharField("dirección IP", max_length=45, null=True, db_column="direccion_ip")
    revert_data = models.TextField("datos para revertir", null=True, db_column="datos_revertir")
    reverts_id = models.BigIntegerField("revierte el registro", null=True, db_column="revierte_id")

    class Meta:
        managed = False
        db_table = "[auditoria].[bitacora]"
        verbose_name = "registro de bitácora"
        verbose_name_plural = "bitácora"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.created_at:%d/%m/%Y %H:%M} {self.module} {self.action}"

    @property
    def module_label(self) -> str:
        return Module(self.module).label if self.module in Module.values else self.module

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise PermissionError("La bitácora no se puede modificar.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("La bitácora no se puede borrar.")
