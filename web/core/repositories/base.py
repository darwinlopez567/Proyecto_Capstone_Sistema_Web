"""Repositorio base: concentra el acceso a datos.

Así las vistas y los servicios no usan el ORM directamente.
"""

from django.db import models


class BaseRepository[ModelT: models.Model]:
    model: type[ModelT]

    def get_by_id(self, pk) -> ModelT | None:
        return self.model.objects.filter(pk=pk).first()

    def list_all(self):
        return self.model.objects.all()

    def add(self, **fields) -> ModelT:
        return self.model.objects.create(**fields)
