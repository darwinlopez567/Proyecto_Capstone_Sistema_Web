# Declaración de periodos sin datos (HU-19): la planta explica por qué no entrega.

import json
from dataclasses import dataclass
from datetime import date

from django.db import IntegrityError, transaction

from apps.uploads.models import NoDataPeriod
from apps.uploads.repositories import NoDataRepository
from core.interfaces import AuditEntry, AuditLogger
from core.models import Category, Plant
from core.modules import Module
from core.permissions import Role

RECENT = 5


class AlreadyDeclaredError(Exception):
    """Otra persona declaró el mismo periodo al mismo tiempo."""


@dataclass(frozen=True)
class NewDeclaration:
    plants: list[Plant]
    category: Category
    start: date
    end: date
    reason: str


class NoDataService:
    def __init__(self, periods: NoDataRepository, audit: AuditLogger):
        self.periods = periods
        self.audit = audit

    def declare(self, data: NewDeclaration, user) -> list[NoDataPeriod]:
        """Registra un periodo por planta, todos con el mismo motivo."""
        try:
            with transaction.atomic():
                periods = self.periods.create(
                    [plant.pk for plant in data.plants],
                    category_id=data.category.pk,
                    period_start=data.start,
                    period_end=data.end,
                    reason=data.reason,
                    user_id=user.pk,
                )
                for period in periods:
                    self._log(user, "declarar_sin_datos", period)
        except IntegrityError as error:
            raise AlreadyDeclaredError from error
        return periods

    def history(self, user):
        return self.periods.visible_to(user)

    def recent(self, user) -> list[NoDataPeriod]:
        return list(self.history(user)[:RECENT])

    def can_cancel(self, period: NoDataPeriod, user) -> bool:
        return period.cancelled_at is None and (user.role == Role.ADMIN or period.user_id == user.pk)

    @transaction.atomic
    def cancel(self, period: NoDataPeriod, user) -> bool:
        cancelled = self.periods.cancel(period, user.pk)
        if cancelled:
            self._log(user, "anular_sin_datos", period)
        return cancelled

    def _log(self, user, action: str, period: NoDataPeriod) -> None:
        details = {
            "Planta": period.plant.name,
            "Categoría": period.category.name,
            "Periodo": period.period_text,
            "Motivo": period.reason,
        }
        entry = AuditEntry(
            user.pk,
            Module.UPLOADS,
            action,
            "periodo_sin_datos",
            str(period.pk),
            new_value=json.dumps(details, ensure_ascii=False),
        )
        self.audit.log(entry)
