# Periodos que se ofrecen en el formulario según la frecuencia de la categoría.

from datetime import date, timedelta

from core.models import Category

WEEKS = 12
MONTHS = 12
MONTH_NAMES = (
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
)  # fmt: skip


def _option(label: str, start: date, end: date) -> dict:
    return {"label": label, "start": start.isoformat(), "end": end.isoformat()}


def recent_weeks(today: date) -> list[dict]:
    """Semanas de lunes a domingo, de la actual hacia atrás."""
    monday = today - timedelta(days=today.weekday())
    options = []
    for index in range(WEEKS):
        start = monday - timedelta(weeks=index)
        end = start + timedelta(days=6)
        label = f"Semana {start.isocalendar().week} · {start:%d/%m/%Y} al {end:%d/%m/%Y}"
        options.append(_option(label, start, end))
    return options


def month_option(day: date) -> dict:
    """Mes completo al que pertenece la fecha."""
    start = day.replace(day=1)
    end = (start + timedelta(days=31)).replace(day=1) - timedelta(days=1)
    return _option(f"{MONTH_NAMES[start.month - 1]} {start.year}", start, end)


def recent_months(today: date) -> list[dict]:
    options = []
    start = today.replace(day=1)
    for _ in range(MONTHS):
        options.append(month_option(start))
        start = (start - timedelta(days=1)).replace(day=1)
    return options


def period_options(today: date) -> dict[str, list[dict]]:
    return {
        Category.Frequency.WEEKLY: recent_weeks(today),
        Category.Frequency.MONTHLY: recent_months(today),
        Category.Frequency.EVENTUAL: [],
    }
