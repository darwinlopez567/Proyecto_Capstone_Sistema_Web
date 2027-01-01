from django import forms

from core.forms import StyledFormMixin


def _whole_number(label: str, low: int, high: int, help_text: str) -> forms.IntegerField:
    message = f"Escriba un número entero del {low} al {high}."
    return forms.IntegerField(
        label=label,
        min_value=low,
        max_value=high,
        help_text=help_text,
        error_messages=dict.fromkeys(("required", "invalid", "min_value", "max_value"), message),
    )


class SettingsForm(StyledFormMixin, forms.Form):
    """Los campos se llaman igual que los parámetros."""

    dias_gracia_entrega = _whole_number(
        "Días de gracia", 0, 60, "Días para cargar después de la fecha límite del calendario de entregas."
    )
    dias_ventana_reapertura = _whole_number(
        "Días para cargar un periodo reabierto",
        1,
        30,
        "Se cuentan después del día en que se aprueba la solicitud.",
    )
    conservar_solo_ultimo_excel = forms.TypedChoiceField(
        label="Excel originales",
        choices=[(1, "Conservar el último de cada usuario"), (0, "No borrar nunca")],
        coerce=int,
    )
    tamano_max_archivo_mb = _whole_number(
        "Tamaño máximo del Excel (MB)", 1, 200, "Un Excel más grande no se puede subir."
    )
