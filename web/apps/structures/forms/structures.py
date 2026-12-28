from django import forms

from apps.structures.models import ColumnRole, DataType
from core.forms import StyledFormMixin


def _clean_text(value: str) -> str:
    return " ".join((value or "").split())


class StructureSettingsForm(StyledFormMixin, forms.Form):
    sheet_name = forms.CharField(
        label="Hoja del Excel",
        max_length=100,
        required=False,
        help_text="Vacío para leer la primera hoja del archivo.",
    )
    header_row = forms.IntegerField(label="Fila de encabezados", min_value=1, max_value=50)

    def clean_sheet_name(self):
        return _clean_text(self.cleaned_data["sheet_name"]) or None


class HeaderImportForm(StyledFormMixin, forms.Form):
    MAX_SIZE = 10 * 1024 * 1024

    file = forms.FileField(
        label="Archivo Excel",
        help_text="Plantilla .xlsx o .xlsm; basta con que tenga la fila de encabezados.",
        widget=forms.ClearableFileInput(attrs={"accept": ".xlsx,.xlsm"}),
    )
    sheet_name = StructureSettingsForm.base_fields["sheet_name"]
    header_row = StructureSettingsForm.base_fields["header_row"]

    def clean_file(self):
        file = self.cleaned_data["file"]
        if not file.name.lower().endswith((".xlsx", ".xlsm")):
            raise forms.ValidationError("Suba un Excel .xlsx o .xlsm (los .xls antiguos no se pueden leer).")
        if file.size > self.MAX_SIZE:
            raise forms.ValidationError("El archivo supera los 10 MB.")
        return file

    def clean_sheet_name(self):
        return _clean_text(self.cleaned_data["sheet_name"]) or None


def check_edges(value: str) -> str:
    """Los nombres no pueden empezar ni terminar con espacios; en el medio sí se permiten."""
    if value != value.strip():
        raise forms.ValidationError("El nombre no puede tener espacios al inicio ni al final.")
    if not value:
        raise forms.ValidationError("Escriba el nombre.")
    return value


class ColumnForm(StyledFormMixin, forms.Form):
    name = forms.CharField(
        label="Nombre en el Excel",
        max_length=150,
        strip=False,
        help_text="Escríbalo exactamente como aparece en el encabezado del Excel.",
    )
    data_type = forms.ChoiceField(label="Tipo de dato", choices=DataType.choices)
    role = forms.ChoiceField(
        label="Rol en el sistema",
        choices=[("", "Sin rol (dato informativo)"), *ColumnRole.choices],
        required=False,
        help_text="Indica qué dato del sistema trae la columna, por ejemplo la fecha de muestreo.",
    )
    required = forms.BooleanField(
        label="Obligatoria",
        required=False,
        help_text=(
            "La columna debe venir en el Excel. Sus celdas pueden quedar vacías o con N/A cuando la planta "
            "no hace ese análisis; para exigir que tengan dato use la regla Obligatorio."
        ),
    )

    def clean_name(self):
        return check_edges(self.cleaned_data["name"])

    def clean_role(self):
        return self.cleaned_data["role"] or None


class AnalysisForm(StyledFormMixin, forms.Form):
    name = forms.CharField(label="Nombre del análisis", max_length=100, strip=False)
    unit = forms.CharField(
        label="Unidad", max_length=20, required=False, help_text="Por ejemplo ppb, mg/kg o UFC/g."
    )
    result_column = forms.ChoiceField(label="Columna del resultado", required=False)
    compliance_column = forms.ChoiceField(label="Columna de cumplimiento (C/NC)", required=False)

    def __init__(self, *args, column_names=(), compliance_names=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["result_column"].choices = [
            ("", "Sin columna de resultado"),
            *((n, n) for n in column_names),
        ]
        self.fields["compliance_column"].choices = [
            ("", "Sin columna C/NC"),
            *((n, n) for n in compliance_names),
        ]

    def clean_name(self):
        return check_edges(self.cleaned_data["name"])

    def clean(self):
        data = super().clean()
        for field in ("unit", "result_column", "compliance_column"):
            data[field] = _clean_text(data.get(field)) or None
        if not data.get("result_column") and not data.get("compliance_column"):
            raise forms.ValidationError("Elija al menos la columna del resultado o la de cumplimiento.")
        return data


class PublishForm(StyledFormMixin, forms.Form):
    notes = forms.CharField(
        label="Descripción del cambio",
        max_length=300,
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Ej.: se agregó la columna de Doxiciclina"}),
    )
