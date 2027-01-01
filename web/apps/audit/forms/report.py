from calendar import monthrange
from datetime import date

from django import forms
from django.contrib.auth import get_user_model

from apps.audit.catalog import action_label
from core.forms import StyledFormMixin
from core.modules import Module

MONTHS = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]  # fmt: skip


class AuditReportForm(StyledFormMixin, forms.Form):
    period = forms.ChoiceField(
        label="Periodo",
        choices=[("mes", "Un mes"), ("rango", "Rango de fechas"), ("todo", "Toda la bitácora")],
        initial="mes",
        widget=forms.RadioSelect,
    )
    month = forms.CharField(label="Mes", required=False, widget=forms.DateInput(attrs={"type": "month"}))
    date_from = forms.DateField(label="Desde", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(label="Hasta", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    user = forms.ModelChoiceField(
        label="Usuario",
        queryset=get_user_model().objects.order_by("email"),
        required=False,
        empty_label="Todos",
    )
    module = forms.ChoiceField(label="Módulo", required=False)
    action = forms.ChoiceField(label="Acción", required=False)

    def __init__(self, *args, actions=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["module"].choices = [("", "Todos"), *Module.choices]
        self.fields["action"].choices = [("", "Todas"), *[(a, action_label(a)) for a in actions]]
        self.fields["month"].initial = date.today().strftime("%Y-%m")

    def clean(self):
        data = super().clean()
        period = data.get("period")
        if period == "mes":
            data["date_from"], data["date_to"], data["label"] = self._month(data.get("month"))
        elif period == "rango":
            start, end = data.get("date_from"), data.get("date_to")
            if not start or not end:
                raise forms.ValidationError("Indique la fecha inicial y la final del rango.")
            if start > end:
                self.add_error("date_to", "La fecha final no puede ser anterior a la inicial.")
            data["label"] = f"Del {start:%d/%m/%Y} al {end:%d/%m/%Y}"
        else:
            data["date_from"] = data["date_to"] = None
            data["label"] = "Toda la bitácora"
        return data

    def _month(self, value):
        try:
            year, month = (int(part) for part in (value or "").split("-"))
            first = date(year, month, 1)
        except ValueError:
            self.add_error("month", "Elija el mes del informe.")
            return None, None, ""
        last = first.replace(day=monthrange(year, month)[1])
        return first, last, f"{MONTHS[month - 1].capitalize()} de {year}"

    def criteria(self) -> dict:
        data = self.cleaned_data
        return {
            "user_id": data["user"].pk if data["user"] else None,
            "module": data["module"],
            "action": data["action"],
            "date_from": data["date_from"],
            "date_to": data["date_to"],
        }

    def filters(self) -> list[tuple[str, str]]:
        data = self.cleaned_data
        module = Module(data["module"]).label if data["module"] else "Todos"
        return [
            ("Usuario", data["user"].email if data["user"] else "Todos"),
            ("Módulo", module),
            ("Acción", action_label(data["action"]) if data["action"] else "Todas"),
        ]
