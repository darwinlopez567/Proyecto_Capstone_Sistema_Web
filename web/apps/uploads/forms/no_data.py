from datetime import date

from django import forms
from django.utils import timezone

from apps.uploads.services import ClosedPeriods, DeliveryService, DeliveryStatus, UploadScope, period_options
from core.forms import StyledFormMixin
from core.models import Category, Plant

MIN_REASON = 10


class NoDataForm(StyledFormMixin, forms.Form):
    plants = forms.ModelMultipleChoiceField(
        label="Plantas",
        queryset=None,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Seleccione al menos una planta."},
    )
    category = forms.ModelChoiceField(
        label="Categoría", queryset=None, empty_label="Seleccione una categoría"
    )
    period = forms.CharField(
        label="Periodo sin datos",
        widget=forms.Select,
        error_messages={"required": "Seleccione el periodo."},
    )
    reason = forms.CharField(
        label="¿Por qué no hay datos?",
        min_length=MIN_REASON,
        max_length=500,
        widget=forms.Textarea(
            attrs={"rows": 3, "placeholder": "Ejemplo: esta semana no hubo producción por mantenimiento."}
        ),
        error_messages={
            "required": "Escriba el motivo.",
            "min_length": f"Explique el motivo con al menos {MIN_REASON} caracteres.",
        },
    )

    def __init__(
        self,
        *args,
        scope: UploadScope,
        frequencies: dict,
        deliveries: DeliveryService,
        closed: ClosedPeriods,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.scope = scope
        self.deliveries = deliveries
        self.closed = closed
        self.periods = {name: items for name, items in period_options(timezone.localdate()).items() if items}
        plant_ids = {plant.pk for plant in scope.plants}
        category_ids = {category.pk for category in scope.categories}
        # Lo que se entrega solo cuando hay datos no necesita declararse.
        self.frequencies = {
            plant_id: {
                category_id: frequency
                for category_id, frequency in items.items()
                if category_id in category_ids and frequency in self.periods
            }
            for plant_id, items in frequencies.items()
            if plant_id in plant_ids
        }
        declarable = {pk for items in self.frequencies.values() for pk in items}
        self.fields["plants"].queryset = Plant.objects.filter(pk__in=plant_ids)
        self.fields["category"].queryset = Category.objects.filter(pk__in=declarable)
        if not scope.chooses_plants:
            del self.fields["plants"]

    @property
    def has_categories(self) -> bool:
        return any(self.frequencies.values())

    @property
    def script_data(self) -> dict:
        """Datos con los que la pantalla llena las categorías y los periodos."""
        return {
            "frequencies": self.frequencies,
            "plants": {plant.pk: plant.name for plant in self.scope.plants},
            "periods": self.periods,
            "period": self["period"].value() or "",
            "closed": self.closed.by_plant(),
            "reopened": self.closed.reopened_by_plant(),
        }

    def clean(self):
        data = super().clean()
        category = data.get("category")
        chosen = data.get("plants") if self.scope.chooses_plants else self.scope.plants
        if not category or not chosen:
            return data
        plants = [plant for plant in chosen if category.pk in self.frequencies.get(plant.pk, {})]
        found = {self.frequencies[plant.pk][category.pk] for plant in plants}
        if not plants:
            self.add_error("category", "Las plantas elegidas no tienen que entregar esta categoría.")
        elif len(found) > 1:
            self.add_error(
                "category",
                "Estas plantas entregan la categoría con distinta frecuencia. Declárelas por separado.",
            )
        elif data.get("period"):
            data["plants"] = plants
            self._check_period(data, found.pop())
        return data

    def _check_period(self, data: dict, frequency: str) -> None:
        option = next((item for item in self.periods[frequency] if item["start"] == data["period"]), None)
        if option is None:
            self.add_error("period", "Seleccione un periodo de la lista.")
            return
        data["start"], data["end"] = date.fromisoformat(option["start"]), date.fromisoformat(option["end"])
        closed = self.closed.problem(data["plants"], data["category"], [(data["start"], data["end"])])
        if closed:
            self.add_error("period", closed)
            return
        ids = [plant.pk for plant in data["plants"]]
        statuses = self.deliveries.statuses(ids, frequency, data["start"], data["end"])
        problems = {
            DeliveryStatus.DELIVERED: "Ya hay datos cargados de ese periodo",
            DeliveryStatus.NO_DATA: "Ya se declaró ese periodo sin datos",
        }
        for status, text in problems.items():
            names = [p.name for p in data["plants"] if statuses[p.pk, data["category"].pk] == status]
            if names:
                self.add_error("period", f"{text}: {', '.join(names)}.")
