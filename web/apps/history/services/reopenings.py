# Reapertura de un periodo cerrado: la planta explica por qué necesita cargarlo (HU-23) y el
# administrador la aprueba por unos días o la rechaza (HU-24).

import json
from dataclasses import dataclass
from datetime import date, timedelta

from django.db import IntegrityError, transaction

from apps.history.models import ReopeningRequest
from apps.history.repositories import ReopeningRepository
from apps.uploads.services import UploadScope, closed_periods, period_options
from core.interfaces import AuditEntry, AuditLogger
from core.models import Category, Plant
from core.modules import Module
from core.parameters import get_int_parameter

Status = ReopeningRequest.Status
WINDOW_DAYS = 3


def window_end(today: date) -> date:
    """Último día para cargar un periodo que se aprueba hoy."""
    return today + timedelta(days=get_int_parameter("dias_ventana_reapertura", WINDOW_DAYS))


class AlreadyRequestedError(Exception):
    """Otra persona pidió la reapertura del mismo periodo al mismo tiempo."""


@dataclass(frozen=True)
class NewRequest:
    plant: Plant
    category: Category
    start: date
    end: date
    reason: str


def _limits(period: dict) -> tuple[date, date]:
    return date.fromisoformat(period["start"]), date.fromisoformat(period["end"])


class ReopeningService:
    def __init__(self, requests: ReopeningRepository, audit: AuditLogger):
        self.requests = requests
        self.audit = audit

    def available(self, user, scope: UploadScope, today: date) -> dict[int, dict[int, list[dict]]]:
        """Periodos cerrados que se pueden pedir, por planta y categoría, sin los que ya están pedidos."""
        closed = closed_periods(user, today)
        options = period_options(today)
        pending = self.requests.pending()
        categories = {category.pk for category in scope.categories}
        result: dict[int, dict[int, list[dict]]] = {}
        for plant in scope.plants:
            for category_id, frequency in scope.frequencies_by_plant.get(plant.pk, {}).items():
                if category_id not in categories:
                    continue
                periods = [
                    period
                    for period in options.get(frequency, [])
                    if closed.is_closed((plant.pk, category_id), *_limits(period))
                    and (plant.pk, category_id, _limits(period)[0]) not in pending
                ]
                if periods:
                    result.setdefault(plant.pk, {})[category_id] = periods
        return result

    def request(self, data: NewRequest, user) -> ReopeningRequest:
        try:
            with transaction.atomic():
                request = self.requests.create(
                    plant=data.plant,
                    category=data.category,
                    period_start=data.start,
                    period_end=data.end,
                    reason=data.reason,
                    user=user,
                )
                self._log(user, "solicitar_reapertura", request)
        except IntegrityError as error:
            raise AlreadyRequestedError from error
        return request

    def can_cancel(self, request: ReopeningRequest, user) -> bool:
        return request.is_pending and request.user_id == user.pk

    @transaction.atomic
    def cancel(self, request: ReopeningRequest, user) -> bool:
        cancelled = self.requests.resolve(request, Status.CANCELLED, user.pk)
        if cancelled:
            self._log(user, "cancelar_reapertura", request)
        return cancelled

    @transaction.atomic
    def approve(self, request: ReopeningRequest, user, today: date) -> date | None:
        """Abre el periodo por unos días. Devuelve el último, o None si la solicitud ya no está pendiente."""
        until = window_end(today)
        if not self.requests.resolve(request, Status.APPROVED, user.pk, open_until=until):
            return None
        self._log(user, "aprobar_reapertura", request, {"Abierto hasta": f"{until:%d/%m/%Y}"})
        return until

    @transaction.atomic
    def reject(self, request: ReopeningRequest, user, answer: str) -> bool:
        rejected = self.requests.resolve(request, Status.REJECTED, user.pk, answer=answer)
        if rejected:
            self._log(user, "rechazar_reapertura", request, {"Respuesta": answer})
        return rejected

    def _log(self, user, action: str, request: ReopeningRequest, extra: dict | None = None) -> None:
        details = {
            "Planta": request.plant.name,
            "Categoría": request.category.name,
            "Periodo": request.period_text,
            "Motivo": request.reason,
        } | (extra or {})
        entry = AuditEntry(
            user.pk,
            Module.REOPENINGS,
            action,
            "solicitud_reapertura",
            str(request.pk),
            new_value=json.dumps(details, ensure_ascii=False),
        )
        self.audit.log(entry)
