from django import forms

from apps.monitoring.repositories import Schedule
from core.delivery_rules import DEFAULT_MONTH_DAY, DEFAULT_WEEKDAY, DeliveryRule
from core.forms import StyledFormMixin
from core.models import Category, Plant

Frequency = Category.Frequency


class RuleForm(StyledFormMixin, forms.Form):
    """Frecuencia y plazo de la regla general."""

    SAME, NEXT = "misma", "siguiente"

    frequency = forms.ChoiceField(label="Frecuencia", choices=Frequency.choices)
    weekday = forms.TypedChoiceField(
        label="Día límite", choices=Category.Weekday.choices, coerce=int, empty_value=None, required=False
    )
    week = forms.ChoiceField(
        label="Semana del plazo",
        choices=[(NEXT, "de la semana siguiente"), (SAME, "de la misma semana")],
        required=False,
    )
    month_day = forms.IntegerField(
        label="Día del mes siguiente",
        min_value=1,
        max_value=31,
        required=False,
        error_messages={
            "invalid": "Escriba un día del 1 al 31.",
            "min_value": "Escriba un día del 1 al 31.",
            "max_value": "Escriba un día del 1 al 31.",
        },
    )

    def __init__(self, *args, rule: DeliveryRule | None = None, **kwargs):
        rule = rule or DeliveryRule(Frequency.WEEKLY)
        kwargs["initial"] = {
            "frequency": rule.frequency,
            "weekday": rule.weekday or DEFAULT_WEEKDAY,
            "week": self.SAME if rule.same_week else self.NEXT,
            "month_day": rule.month_day or DEFAULT_MONTH_DAY,
        } | kwargs.get("initial", {})
        super().__init__(*args, **kwargs)

    def clean(self):
        data = super().clean()
        frequency = data.get("frequency")
        if frequency == Frequency.WEEKLY and not data.get("weekday") and "weekday" not in self.errors:
            self.add_error("weekday", "Elija el día límite.")
        if frequency == Frequency.MONTHLY and not data.get("month_day") and "month_day" not in self.errors:
            self.add_error("month_day", "Escriba el día límite.")
        return data

    def rule(self) -> DeliveryRule:
        data = self.cleaned_data
        if data["frequency"] == Frequency.WEEKLY:
            return DeliveryRule(Frequency.WEEKLY, data["weekday"], data["week"] == self.SAME)
        if data["frequency"] == Frequency.MONTHLY:
            return DeliveryRule(Frequency.MONTHLY, month_day=data["month_day"])
        return DeliveryRule(Frequency.EVENTUAL)


class PlantRuleForm(RuleForm):
    """Regla de una planta: la general, una propia o no aplica."""

    GENERAL, NOT_APPLICABLE = "GENERAL", "NO_APLICA"

    def __init__(self, *args, plant: Plant, **kwargs):
        super().__init__(*args, **kwargs)
        self.plant = plant
        self.fields["frequency"].choices = [
            (self.GENERAL, "Regla general"),
            *Frequency.choices,
            (self.NOT_APPLICABLE, "No aplica"),
        ]
        for name, field in self.fields.items():
            field.widget.attrs["aria-label"] = f"{self.fields[name].label} de {plant.name}"


class ScheduleForm:
    """Regla general y una fila por planta activa."""

    def __init__(self, data=None, *, schedule: Schedule, plants: list[Plant]):
        self.general = RuleForm(data, prefix="general", rule=schedule.general)
        self.plants = [self._plant_form(data, schedule, plant) for plant in plants]

    def _plant_form(self, data, schedule: Schedule, plant: Plant) -> PlantRuleForm:
        rule = schedule.plants.get(plant.pk)
        initial = {}
        if plant.pk not in schedule.plants:
            initial["frequency"] = PlantRuleForm.NOT_APPLICABLE
        elif rule is None:
            initial["frequency"] = PlantRuleForm.GENERAL
        return PlantRuleForm(
            data, prefix=f"planta-{plant.pk}", plant=plant, rule=rule or schedule.general, initial=initial
        )

    def is_valid(self) -> bool:
        return all([form.is_valid() for form in (self.general, *self.plants)])

    @property
    def has_errors(self) -> bool:
        return any(form.errors for form in (self.general, *self.plants))

    def plant_rules(self) -> dict[int, DeliveryRule | None]:
        rules = {}
        for form in self.plants:
            choice = form.cleaned_data["frequency"]
            if choice != PlantRuleForm.NOT_APPLICABLE:
                rules[form.plant.pk] = None if choice == PlantRuleForm.GENERAL else form.rule()
        return rules
