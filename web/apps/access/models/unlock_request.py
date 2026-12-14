# Solicitud que hace un usuario bloqueado para que el administrador lo desbloquee.

from django.conf import settings
from django.db import models


class UnlockRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDIENTE", "Pendiente"
        ATTENDED = "ATENDIDA", "Atendida"
        REJECTED = "RECHAZADA", "Rechazada"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="unlock_requests",
        verbose_name="usuario",
    )
    reason = models.CharField("motivo", max_length=500, blank=True)
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField("solicitada", auto_now_add=True)
    resolved_at = models.DateTimeField("atendida", null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="atendida por",
    )

    class Meta:
        db_table = "solicitud_desbloqueo"
        verbose_name = "solicitud de desbloqueo"
        verbose_name_plural = "solicitudes de desbloqueo"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} ({self.get_status_display()})"
