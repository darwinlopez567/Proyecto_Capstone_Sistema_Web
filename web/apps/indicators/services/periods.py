# Meses como números AAAAMM: se ordenan solos y coinciden con las fechas del modelo dimensional.

from datetime import date, datetime

from django.utils import timezone

NAMES = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")
FULL_NAMES = (
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
)  # fmt: skip


def month_of(day: date) -> int:
    return day.year * 100 + day.month


def month_label(month: int) -> str:
    return f"{NAMES[month % 100 - 1]} {month // 100}"


def next_month(month: int) -> int:
    return month + 1 if month % 100 < 12 else month + 89


def months_between(months) -> list[int]:
    """Del primero al último, sin saltarse los que no tienen datos."""
    if not months:
        return []
    result, last = [min(months)], max(months)
    while result[-1] < last:
        result.append(next_month(result[-1]))
    return result


def month_span(month: int) -> tuple[datetime, datetime]:
    """Desde el primer instante del mes hasta el primero del siguiente, en hora local."""
    limits = (date(value // 100, value % 100, 1) for value in (month, next_month(month)))
    start, end = (timezone.make_aware(datetime(day.year, day.month, 1)) for day in limits)
    return start, end
