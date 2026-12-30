# Regla de entrega: cada cuánto se entrega una categoría y hasta cuándo hay plazo.

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta

from core.models import Category

Frequency = Category.Frequency
DEFAULT_WEEKDAY = Category.Weekday.FRIDAY
DEFAULT_MONTH_DAY = 5


@dataclass(frozen=True)
class DeliveryRule:
    frequency: str
    weekday: int | None = None
    same_week: bool = False
    month_day: int | None = None

    @classmethod
    def of(cls, item) -> "DeliveryRule":
        """Lee la regla de una categoría o de la excepción de una planta, sin los datos que no usa."""
        if item.frequency == Frequency.WEEKLY:
            return cls(item.frequency, item.deadline_day or DEFAULT_WEEKDAY, bool(item.same_week))
        if item.frequency == Frequency.MONTHLY:
            return cls(item.frequency, month_day=item.month_day or DEFAULT_MONTH_DAY)
        return cls(item.frequency)

    @classmethod
    def load(cls, fields: dict) -> "DeliveryRule":
        """Lee la regla guardada con fields()."""
        return cls(fields["frequency"], fields["deadline_day"], fields["same_week"], fields["month_day"])

    def fields(self) -> dict:
        """Valores con los que se guarda en la categoría o en la planta."""
        return {
            "frequency": self.frequency,
            "deadline_day": self.weekday,
            "same_week": self.same_week,
            "month_day": self.month_day,
        }

    def deadline(self, period_start: date) -> date | None:
        """Último día para entregar el periodo que empieza en esa fecha; None si no tiene plazo."""
        if self.frequency == Frequency.WEEKLY:
            return period_start + timedelta(days=self.weekday - 1 + (0 if self.same_week else 7))
        if self.frequency == Frequency.MONTHLY:
            following = (period_start.replace(day=1) + timedelta(days=31)).replace(day=1)
            last_day = monthrange(following.year, following.month)[1]
            return following.replace(day=min(self.month_day, last_day))
        return None

    @property
    def label(self) -> str:
        return Frequency(self.frequency).label

    @property
    def deadline_text(self) -> str:
        if self.frequency == Frequency.WEEKLY:
            week = "la misma semana" if self.same_week else "la semana siguiente"
            return f"hasta el {Category.Weekday(self.weekday).label.lower()} de {week}"
        if self.frequency == Frequency.MONTHLY:
            return f"hasta el día {self.month_day} del mes siguiente"
        return "sin plazo"

    @property
    def text(self) -> str:
        if self.frequency == Frequency.EVENTUAL:
            return self.label
        return f"{self.label}, {self.deadline_text}"
