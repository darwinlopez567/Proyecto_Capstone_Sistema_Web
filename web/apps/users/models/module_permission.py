# Permiso de un usuario sobre un módulo: ver, ejecutar y configurar.

from django.conf import settings
from django.db import models

from core.modules import Module


class ModulePermission(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="module_permissions"
    )
    module = models.CharField("módulo", max_length=20, choices=Module.choices)
    can_view = models.BooleanField("ver", default=False)
    can_execute = models.BooleanField("ejecutar", default=False)
    can_configure = models.BooleanField("configurar", default=False)

    class Meta:
        db_table = "usuario_permiso"
        verbose_name = "permiso por módulo"
        verbose_name_plural = "permisos por módulo"
        constraints = [models.UniqueConstraint(fields=["user", "module"], name="uq_usuario_permiso")]

    def actions(self) -> set[str]:
        flags = {"ver": self.can_view, "ejecutar": self.can_execute, "configurar": self.can_configure}
        return {action for action, enabled in flags.items() if enabled}
