from datetime import date

from django import forms

from apps.monitoring.services import CellStatus, Period, recent_weeks
from core.forms import StyledFormMixin
from core.models import Plant


class BoardFilterForm(StyledFormMixin, forms.Form):
    """Filtros del semáforo. Un valor que no está en las listas se ignora."""

    week = forms.ChoiceField(label="Semana", required=False)
    plant = forms.ChoiceField(label="Planta", required=False)
    status = forms.ChoiceField(
        label="Mostrar",
        required=False,
        choices=[
            ("", "Todas las plantas"),
            (CellStatus.OVERDUE, "Con entregas vencidas"),
            (CellStatus.DUE, "Con entregas por vencer"),
            (CellStatus.NO_DATA, "Con periodos sin datos"),
        ],
    )

    def __init__(self, data, *, plants: list[Plant], today: date):
        # Al entrar se muestra la última semana terminada, que es la que toca entregar.
        self.weeks = {week.start.isoformat(): week for week in recent_weeks(today)}
        self.default_week = list(self.weeks)[1]
        self.plants = plants
        super().__init__({"week": self.default_week} | {key: value for key, value in data.items() if value})
        self.fields["week"].choices = [(key, week.label) for key, week in self.weeks.items()]
        self.fields["plant"].choices = [("", "Todas"), *((str(plant.pk), plant.name) for plant in plants)]
        if len(plants) < 2:
            del self.fields["plant"], self.fields["status"]
        self.full_clean()

    @property
    def week_period(self) -> Period:
        return self.weeks[self.cleaned_data.get("week") or self.default_week]

    @property
    def chosen_plants(self) -> list[Plant]:
        chosen = self.cleaned_data.get("plant")
        return [plant for plant in self.plants if not chosen or str(plant.pk) == chosen]

    @property
    def chosen_status(self) -> str:
        return self.cleaned_data.get("status", "")
