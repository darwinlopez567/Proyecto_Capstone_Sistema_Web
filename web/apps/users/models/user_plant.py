# Plantas en las que trabaja un usuario. Puede ser más de una, por ejemplo
# un complejo que llena un solo Excel para varias plantas.

from django.conf import settings
from django.db import models

from core.models import Plant


class UserPlant(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    plant = models.ForeignKey(Plant, on_delete=models.DO_NOTHING, db_constraint=False, related_name="+")

    class Meta:
        db_table = "usuario_planta"
        constraints = [models.UniqueConstraint(fields=["user", "plant"], name="uq_usuario_planta")]
