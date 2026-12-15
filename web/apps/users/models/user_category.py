# Categorías que un usuario puede cargar y consultar (alcance de datos).

from django.conf import settings
from django.db import models

from core.models import Category


class UserCategory(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    category = models.ForeignKey(Category, on_delete=models.DO_NOTHING, db_constraint=False, related_name="+")

    class Meta:
        db_table = "usuario_categoria"
        constraints = [models.UniqueConstraint(fields=["user", "category"], name="uq_usuario_categoria")]
