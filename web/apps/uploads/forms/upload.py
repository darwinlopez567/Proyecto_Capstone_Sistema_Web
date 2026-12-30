import zipfile

from django import forms

from apps.uploads.services import ClosedPeriods, UploadLimits, UploadScope
from core.forms import StyledFormMixin
from core.models import Category, Plant
from core.parameters import get_int_parameter

from .ranges import range_formset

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
    RANGE, RANGES, HISTORIC = "rango", "rangos", "historico"

    plants = forms.ModelMultipleChoiceField(
        label="Plantas",
        queryset=None,
        widget=forms.CheckboxSelectMultiple,
        error_messages={"required": "Seleccione al menos una planta."},
    )
    category = forms.ModelChoiceField(
        label="Categoría", queryset=None, empty_label="Seleccione una categoría"
    )
    mode = forms.ChoiceField(
        label="Datos a ejecutar",
        choices=[
            (RANGE, "Un rango de fechas"),
            (RANGES, "Varios rangos de fechas"),
            (HISTORIC, "Todo el archivo (histórico)"),
        ],
        initial=RANGE,
        required=False,
    )
    file = forms.FileField(
        label="Archivo Excel",
        error_messages={"required": "Seleccione el archivo Excel."},
        widget=forms.FileInput(attrs={"accept": ",".join(EXTENSIONS)}),
    )

    def __init__(self, *args, scope: UploadScope, limits: UploadLimits, closed: ClosedPeriods, **kwargs):
        super().__init__(*args, **kwargs)
        self.scope = scope
        self.limits = limits
        self.closed = closed
        data = self.data if self.is_bound else None
        self.ranges = range_formset(
            data, count=limits.max_ranges, max_months=limits.max_months, first=self.initial.get("range")
        )
        self.max_mb = get_int_parameter("tamano_max_archivo_mb", 50)
        self.fields["plants"].queryset = Plant.objects.filter(pk__in=[p.pk for p in scope.plants])
        self.fields["category"].queryset = Category.objects.filter(pk__in=[c.pk for c in scope.categories])
        if not scope.chooses_plants:
            del self.fields["plants"]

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
        mode = data.get("mode") or self.RANGE
        data["is_historic"] = mode == self.HISTORIC
        category = data.get("category")
        chosen = data.get("plants") if self.scope.chooses_plants else self.scope.plants
        if category and chosen:
            data["plants"] = self.scope.plants_for(category, chosen)
            if not data["plants"]:
                self.add_error("category", "Ninguna de las plantas elegidas entrega esta categoría.")
            elif data["is_historic"]:
                self._check_historic(data["plants"], category)
        if not data["is_historic"]:
            self._check_ranges(data, mode)
            self._check_closed(data)
        return data

    def _check_historic(self, plants, category) -> None:
        used_up = [p.name for p in plants if self.limits.historic_left(p.pk, category.pk) == 0]
        if used_up:
            self.add_error(
                "mode",
                f"{', '.join(used_up)} ya usó sus {self.limits.max_historic} cargas históricas de esta "
                "categoría. Use un rango de fechas o pida al administrador que cargue el histórico.",
            )

    def _check_closed(self, data: dict) -> None:
        if data.get("category") and data.get("plants") and data.get("ranges"):
            problem = self.closed.problem(data["plants"], data["category"], data["ranges"])
            if problem:
                self.add_error("mode", problem)

    def _check_ranges(self, data: dict, mode: str) -> None:
        """Con un solo rango se usa el primero, aunque haya otros escritos."""
        if mode == self.RANGES or not self.ranges.forms:
            if self.ranges.is_valid():
                data["ranges"] = self.ranges.ranges()
            else:
                self.add_error("mode", list(self.ranges.non_form_errors()) or "Revise las fechas.")
            return
        first = self.ranges.forms[0]
        if first.is_valid():
            data["ranges"] = [(first.cleaned_data["start"], first.cleaned_data["end"])]
        else:
            self.add_error("mode", "Revise las fechas.")
