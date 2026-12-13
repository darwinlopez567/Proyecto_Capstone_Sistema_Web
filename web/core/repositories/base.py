"""Repositorio base: concentra el acceso a datos para que las vistas y servicios no usen el ORM directamente."""

from typing import Generic, TypeVar

from django.db import models

ModelT = TypeVar("ModelT", bound=models.Model)


class BaseRepository(Generic[ModelT]):
    model: type[ModelT]

    def get_by_id(self, pk) -> ModelT | None:
        return self.model.objects.filter(pk=pk).first()

    def list_all(self):
        return self.model.objects.all()

    def add(self, **fields) -> ModelT:
        return self.model.objects.create(**fields)
