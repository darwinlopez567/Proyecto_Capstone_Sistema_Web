# Correos pendientes (patrón outbox): los módulos solo insertan aquí y el
# servicio de tareas programadas es el único que los envía.

from django.db import models


class OutboxEmail(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDIENTE", "Pendiente"
        SENT = "ENVIADO", "Enviado"
        FAILED = "FALLIDO", "Fallido"

    to = models.CharField("destinatarios", max_length=1000)
    subject = models.CharField("asunto", max_length=200)
    body = models.TextField("texto")
    html_body = models.TextField("HTML", blank=True)
    status = models.CharField("estado", max_length=10, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField("intentos", default=0)
    last_error = models.CharField("último error", max_length=500, blank=True)
    audit = models.TextField("registro para la bitácora al enviarse", blank=True)
    created_at = models.DateTimeField("creado", auto_now_add=True)
    sent_at = models.DateTimeField("enviado", null=True, blank=True)

    class Meta:
        db_table = "correo_pendiente"
        verbose_name = "correo pendiente"
        verbose_name_plural = "correos pendientes"
        ordering = ["created_at"]
        indexes = [models.Index(fields=["status", "created_at"], name="ix_correo_estado")]

    def __str__(self):
        return f"{self.subject} → {self.to}"

    @property
    def recipients(self) -> list[str]:
        return [address.strip() for address in self.to.split(",") if address.strip()]


class OutboxAttachment(models.Model):
    """Archivo ya guardado en crudo.archivo que se adjunta al enviar el correo."""

    email = models.ForeignKey(OutboxEmail, on_delete=models.CASCADE, related_name="attachments")
    file_id = models.IntegerField("archivo", db_index=True)
    name = models.CharField("nombre", max_length=255)

    class Meta:
        db_table = "correo_adjunto"
        verbose_name = "adjunto de correo"
        verbose_name_plural = "adjuntos de correo"

    def __str__(self):
        return self.name
