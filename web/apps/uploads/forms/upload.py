import zipfile

from django import forms
from django.utils import timezone

from apps.uploads.services import UploadScope
from core.forms import StyledFormMixin
from core.models import Category, Plant
from core.parameters import get_int_parameter

EXTENSIONS = (".xlsx", ".xlsm")


def is_excel(file) -> bool:
    """Un .xlsx o .xlsm es un zip con el libro de Excel dentro."""
    try:
        with zipfile.ZipFile(file) as package:
            return "xl/workbook.xml" in package.namelist()
    except zipfile.BadZipFile:
        return False
    finally:
        file.seek(0)


class UploadForm(StyledFormMixin, forms.Form):
    RANGE, HISTORIC = "rango", "historico"

    plant = forms.ModelChoiceField(label="Planta", queryset=None, empty_label="Seleccione una planta")
    category = forms.ModelChoiceField(
        label="Categoría", queryset=None, empty_label="Seleccione una categoría"
    )
    mode = forms.ChoiceField(
        label="Datos a ejecutar",
        choices=[(RANGE, "Un rango de fechas"), (HISTORIC, "Todo el archivo (histórico)")],
        initial=RANGE,
        required=False,
    )
    start = forms.DateField(
        label="Desde", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    end = forms.DateField(
        label="Hasta", required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
    )
    file = forms.FileField(
        label="Archivo Excel",
        error_messages={"required": "Seleccione el archivo Excel."},
        widget=forms.FileInput(attrs={"accept": ",".join(EXTENSIONS)}),
    )

    def __init__(self, *args, scope: UploadScope, can_load_historic: bool, **kwargs):
        super().__init__(*args, **kwargs)
        self.scope = scope
        self.can_load_historic = can_load_historic
        self.max_mb = get_int_parameter("tamano_max_archivo_mb", 50)
        self.fields["plant"].queryset = Plant.objects.filter(pk__in=[p.pk for p in scope.plants])
        self.fields["category"].queryset = Category.objects.filter(pk__in=[c.pk for c in scope.categories])
        if not scope.chooses_plant:
            del self.fields["plant"]
        if not can_load_historic:
            self.fields["mode"].choices = self.fields["mode"].choices[:1]

    def clean_category(self):
        category = self.cleaned_data["category"]
        if category.pk not in self.scope.ready_ids:
            raise forms.ValidationError(
                "Esta categoría no tiene una estructura publicada. Pida al administrador que la publique."
            )
        return category

    def clean_file(self):
        file = self.cleaned_data["file"]
        if not file.name.lower().endswith(EXTENSIONS):
            raise forms.ValidationError("Suba un Excel .xlsx o .xlsm (los .xls antiguos no se pueden leer).")
        if file.size > self.max_mb * 1024 * 1024:
            raise forms.ValidationError(f"El archivo supera los {self.max_mb} MB.")
        if not is_excel(file):
            raise forms.ValidationError("El archivo está dañado o no es un Excel.")
        return file

    def clean(self):
        data = super().clean()
        data["is_historic"] = data.get("mode") == self.HISTORIC
        if data["is_historic"]:
            data["start"] = data["end"] = None
        else:
            self._check_dates(data)
        category = data.get("category")
        if category and (data.get("plant") or not self.scope.chooses_plant):
            data["plants"] = self.scope.plants_for(category, data.get("plant"))
            if not data["plants"]:
                self.add_error("category", "La planta seleccionada no entrega esta categoría.")
        return data

    def _check_dates(self, data: dict) -> None:
        for field in ("start", "end"):
            if not data.get(field) and field not in self.errors:
                self.add_error(field, "Escriba la fecha.")
        start, end = data.get("start"), data.get("end")
        if start and start > timezone.localdate():
            self.add_error("start", "La fecha de inicio no puede ser futura.")
        if start and end and start > end:
            self.add_error("end", "La fecha final no puede ser anterior a la inicial.")
