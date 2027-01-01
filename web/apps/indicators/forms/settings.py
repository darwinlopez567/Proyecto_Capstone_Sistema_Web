from itertools import groupby

from django import forms

from core.forms import StyledFormMixin


def _value(label: str, low: int, high: int) -> forms.IntegerField:
    message = f"Escriba un número entero del {low} al {high}."
    return forms.IntegerField(
        label=label,
        min_value=low,
        max_value=high,
        error_messages=dict.fromkeys(("required", "invalid", "min_value", "max_value"), message),
    )


class BaselineForm(StyledFormMixin, forms.Form):
    """Los campos se llaman igual que los parámetros."""

    antes_datos_correctos = _value("Datos correctos (%)", 0, 100)
    antes_registros_rechazados = _value("Registros rechazados (%)", 0, 100)
    antes_dias_espera = _value("Días de espera de la información", 0, 365)
    antes_dias_actualizar = _value("Días para actualizar los indicadores", 0, 365)
    antes_horas_demora = _value("Demora de la consolidación (horas)", 0, 720)

    def clean(self):
        data = super().clean()
        good, bad = data.get("antes_datos_correctos"), data.get("antes_registros_rechazados")
        if good is not None and bad is not None and good + bad != 100:
            self.add_error(
                "antes_registros_rechazados", "Datos correctos y registros rechazados deben sumar 100 %."
            )
        return data


class PathogenForm(forms.Form):
    pathogens = forms.ModelMultipleChoiceField(queryset=None, required=False)

    def __init__(self, *args, analyses, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["pathogens"].queryset = analyses
        self._analyses = list(analyses)

    def groups(self) -> list[dict]:
        """Análisis por categoría, con los que ya están marcados."""
        if self.is_bound:
            marked = {int(pk) for pk in self.data.getlist("pathogens") if pk.isdigit()}
        else:
            marked = {analysis.pk for analysis in self._analyses if analysis.is_pathogen}
        return [
            {
                "category": category,
                "items": (items := [(analysis, analysis.pk in marked) for analysis in analyses]),
                "marked": sum(checked for _, checked in items),
            }
            for category, analyses in groupby(self._analyses, key=lambda analysis: analysis.category)
        ]
