from datetime import date

from django import forms

from core.forms import StyledFormMixin
from core.models import Category, Plant

MIN_REASON = 10


class ReopeningForm(StyledFormMixin, forms.Form):
    plant = forms.ModelChoiceField(
        label="Planta",
        queryset=None,
        empty_label="Seleccione una planta",
        error_messages={"required": "Seleccione la planta."},
    )
    category = forms.ModelChoiceField(
        label="Categoría",
        queryset=None,
        empty_label="Seleccione una categoría",
        error_messages={"required": "Seleccione la categoría."},
    )
    period = forms.CharField(
        label="Periodo cerrado",
        widget=forms.Select,
        help_text="Se muestran los periodos cerrados de las últimas 12 semanas o los últimos 12 meses "
        "que todavía no se han pedido.",
        error_messages={"required": "Seleccione el periodo."},
    )
    reason = forms.CharField(
        label="¿Por qué necesita cargarlo?",
        min_length=MIN_REASON,
        max_length=500,
        widget=forms.Textarea(
            attrs={"rows": 3, "placeholder": "Ejemplo: el laboratorio entregó los resultados con retraso."}
        ),
        error_messages={
            "required": "Escriba el motivo.",
            "min_length": f"Explique el motivo con al menos {MIN_REASON} caracteres.",
        },
    )

    def __init__(self, *args, available: dict[int, dict[int, list[dict]]], **kwargs):
        super().__init__(*args, **kwargs)
        self.available = available
        categories = {pk for items in available.values() for pk in items}
        self.fields["plant"].queryset = Plant.objects.filter(pk__in=available)
        self.fields["category"].queryset = Category.objects.filter(pk__in=categories)
        if len(available) == 1:
            self.initial.setdefault("plant", next(iter(available)))

    @property
    def script_data(self) -> dict:
        """Datos con los que la pantalla llena las categorías y los periodos de cada planta."""
        return {"available": self.available, "period": self["period"].value() or ""}

    def clean(self):
        data = super().clean()
        plant, category, start = data.get("plant"), data.get("category"), data.get("period")
        if not plant or not category or not start:
            return data
        periods = self.available[plant.pk].get(category.pk, [])
        period = next((item for item in periods if item["start"] == start), None)
        if period is None:
            self.add_error("period", "Seleccione un periodo cerrado que todavía no se haya pedido.")
        else:
            data["start"], data["end"] = (date.fromisoformat(period[key]) for key in ("start", "end"))
        return data


class RejectionForm(StyledFormMixin, forms.Form):
    answer = forms.CharField(
        label="¿Por qué se rechaza?",
        min_length=MIN_REASON,
        max_length=500,
        widget=forms.Textarea(
            attrs={"rows": 3, "placeholder": "Ejemplo: esos datos ya se cargaron en la semana 50."}
        ),
        help_text="La planta verá esta respuesta.",
        error_messages={
            "required": "Escriba por qué se rechaza.",
            "min_length": f"Explique la respuesta con al menos {MIN_REASON} caracteres.",
        },
    )
