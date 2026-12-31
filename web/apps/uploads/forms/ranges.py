# Rangos de fechas que se van a ejecutar del archivo.

from django import forms
from django.utils import timezone

from apps.uploads.services import last_allowed_day
from core.forms import StyledFormMixin


class DateRangeForm(StyledFormMixin, forms.Form):
    start = forms.DateField(
        label="Desde",
        error_messages={"required": "Escriba la fecha."},
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    end = forms.DateField(
        label="Hasta",
        error_messages={"required": "Escriba la fecha."},
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    def __init__(self, *args, max_months: int | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.max_months = max_months

    def clean(self):
        data = super().clean()
        start, end = data.get("start"), data.get("end")
        if start and start > timezone.localdate():
            self.add_error("start", "La fecha de inicio no puede ser futura.")
        if start and end and start > end:
            self.add_error("end", "La fecha final no puede ser anterior a la inicial.")
        elif start and end and self.max_months and end > last_allowed_day(start, self.max_months):
            self.add_error("end", f"El rango no puede pasar de {self.max_months} meses.")
        return data


class BaseRangeFormSet(forms.BaseFormSet):
    def clean(self):
        if any(self.errors):
            return
        ranges = self.ranges()
        for (_, previous_end), (start, _) in zip(ranges, ranges[1:], strict=False):
            if start <= previous_end:
                raise forms.ValidationError("Los rangos no pueden repetir fechas entre sí.")

    def ranges(self) -> list[tuple]:
        filled = [form.cleaned_data for form in self.forms if form.cleaned_data.get("start")]
        return sorted((data["start"], data["end"]) for data in filled)


def range_formset(data, *, count: int, max_months: int | None, first: dict | None = None) -> BaseRangeFormSet:
    """Un formulario por rango; solo el primero es obligatorio y puede venir lleno."""
    factory = forms.formset_factory(
        DateRangeForm,
        formset=BaseRangeFormSet,
        extra=count - 1,
        min_num=1,
        max_num=count,
        absolute_max=count,
        validate_max=True,
    )
    return factory(
        data, prefix="rangos", initial=[first] if first else None, form_kwargs={"max_months": max_months}
    )
