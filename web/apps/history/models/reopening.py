# Solicitudes para volver a abrir un periodo cerrado (HU-23). La tabla la crean los scripts de database/.

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import Category, Plant


class ReopeningRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDIENTE", "Pendiente"
        APPROVED = "APROBADA", "Aprobada"
        REJECTED = "RECHAZADA", "Rechazada"
        CANCELLED = "CANCELADA", "Cancelada"

    id = models.AutoField(primary_key=True, db_column="solicitud_id")
    plant = models.ForeignKey(Plant, on_delete=models.DO_NOTHING, db_column="planta_id")
    category = models.ForeignKey(Category, on_delete=models.DO_NOTHING, db_column="categoria_id")
    period_start = models.DateField("inicio del periodo", db_column="periodo_inicio")
    period_end = models.DateField("fin del periodo", db_column="periodo_fin")
    reason = models.CharField("motivo", max_length=500, db_column="motivo")
    status = models.CharField(
        "estado", max_length=20, choices=Status.choices, default=Status.PENDING, db_column="estado"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.DO_NOTHING,
        db_column="usuario_id",
        db_constraint=False,
        related_name="+",
    )
    created_at = models.DateTimeField("fecha de solicitud", default=timezone.now, db_column="creado_en")
    resolved_at = models.DateTimeField("fecha de resolución", null=True, db_column="resuelto_en")
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.DO_NOTHING,
        null=True,
        db_column="resuelto_por",
        db_constraint=False,
        related_name="+",
    )

    answer = models.CharField("respuesta", max_length=500, null=True, db_column="respuesta")
    open_until = models.DateField("último día para cargar", null=True, db_column="abierto_hasta")

    class Meta:
        managed = False
        db_table = "[crudo].[solicitud_reapertura]"
        verbose_name = "solicitud de reapertura"
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["plant", "category", "period_start", "period_end"],
                condition=models.Q(status="PENDIENTE"),
                name="UX_reapertura_pendiente",
            )
        ]

    def __str__(self):
        return f"{self.plant} · {self.category} · {self.period_text}"

    @property
    def period_text(self) -> str:
        return f"{self.period_start:%d/%m/%Y} al {self.period_end:%d/%m/%Y}"

    @property
    def is_pending(self) -> bool:
        return self.status == self.Status.PENDING

    @property
    def is_open(self) -> bool:
        """Se aprobó y la planta todavía puede cargar."""
        return self.status == self.Status.APPROVED and self.open_until >= timezone.localdate()

    @property
    def tone(self) -> str:
        return TONES[self.status]


Status = ReopeningRequest.Status
TONES = {Status.PENDING: "amber", Status.APPROVED: "green", Status.REJECTED: "red", Status.CANCELLED: "gray"}
