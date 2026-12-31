# Estado de cada celda del semáforo: qué pasó con la entrega y si todavía hay plazo.

from dataclasses import dataclass
from datetime import date

from django.db import models

from apps.uploads.services import DeliveryStatus
from core.delivery_rules import DeliveryRule
from core.models import Category, Plant


class CellStatus(models.TextChoices):
    DELIVERED = "entregado", "Entregado"
    DUE = "por_vencer", "Por vencer"
    OVERDUE = "vencido", "Vencido sin entregar"
    NO_DATA = "sin_datos", "No hay datos"
    EVENTUAL = "eventual", "Cuando haya datos"
    NOT_APPLICABLE = "no_aplica", "No aplica"

    @property
    def tone(self) -> str:
        return TONES[self]


TONES = {
    CellStatus.DELIVERED: "green",
    CellStatus.DUE: "amber",
    CellStatus.OVERDUE: "red",
    CellStatus.NO_DATA: "blue",
    CellStatus.EVENTUAL: "purple",
    CellStatus.NOT_APPLICABLE: "gray",
}


def cell_status(delivery: DeliveryStatus, rule: DeliveryRule, start: date, today: date) -> CellStatus:
    """Estado de un periodo que empieza en start. El día límite todavía está dentro del plazo."""
    deadline = rule.deadline(start)
    if deadline is None:
        return CellStatus.EVENTUAL
    if delivery == DeliveryStatus.DELIVERED:
        return CellStatus.DELIVERED
    if delivery == DeliveryStatus.NO_DATA:
        return CellStatus.NO_DATA
    return CellStatus.OVERDUE if today > deadline else CellStatus.DUE


@dataclass(frozen=True)
class Cell:
    plant: Plant
    category: Category
    status: CellStatus
    deadline: date | None = None
    is_closed: bool = False
    is_reopened: bool = False
    is_today: bool = False
    has_data: bool = False

    @property
    def text(self) -> str:
        if self.status == CellStatus.DUE:
            return "Vence hoy" if self.is_today else f"Vence {self.deadline:%d/%m}"
        if self.status == CellStatus.OVERDUE:
            if self.is_reopened:
                return "Reabierto"
            if self.is_closed:
                return "Cerrado"
            return f"Venció {self.deadline:%d/%m}"
        if self.status == CellStatus.EVENTUAL and self.has_data:
            return "Con datos"
        return self.status.label
