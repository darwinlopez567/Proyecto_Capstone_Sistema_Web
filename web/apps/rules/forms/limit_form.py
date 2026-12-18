from datetime import date

from django import forms

from apps.rules.models import Product
from core.forms import StyledFormMixin

# Fecha desde la que hay datos históricos; un límite sin fecha de inicio rige desde ahí.
HISTORY_START = date(2019, 1, 1)


class LimitForm(StyledFormMixin, forms.Form):
    analysis = forms.ModelChoiceField(label="Análisis", queryset=None, empty_label="Elija el análisis")
    product = forms.ModelChoiceField(
        label="Producto",
        queryset=Product.objects.none(),
        required=False,
        empty_label="Todos (límite general)",
        help_text="Un límite por producto reemplaza al general para ese producto.",
    )
    kind = forms.ChoiceField(
        label="Tipo de límite",
        choices=[("numero", "Numérico (mínimo y/o máximo)"), ("texto", "Valor esperado (texto)")],
        initial="numero",
        widget=forms.RadioSelect,
    )
    minimum = forms.DecimalField(label="Mínimo", required=False, max_digits=18, decimal_places=6)
    maximum = forms.DecimalField(label="Máximo", required=False, max_digits=18, decimal_places=6)
    text = forms.CharField(
        label="Valor esperado", max_length=100, required=False, help_text="Por ejemplo: Ausencia."
    )
    unit = forms.CharField(label="Unidad", max_length=20, required=False)
    valid_from = forms.DateField(
        label="Vigente desde",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Vacío: rige para todos los datos desde 2019.",
    )
    valid_to = forms.DateField(
        label="Vigente hasta",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Vacío: sigue vigente.",
    )

    def __init__(self, *args, analyses, products, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["analysis"].queryset = analyses
        self.fields["product"].queryset = products

    def clean(self):
        cleaned = super().clean()
        low, high = cleaned.get("minimum"), cleaned.get("maximum")
        if cleaned.get("kind") == "texto":
            cleaned["minimum"] = cleaned["maximum"] = None
            if not (cleaned.get("text") or "").strip():
                self.add_error("text", "Escriba el valor esperado.")
        else:
            cleaned["text"] = None
            if low is None and high is None:
                self.add_error("maximum", "Indique un mínimo, un máximo o ambos.")
            elif low is not None and high is not None and low > high:
                self.add_error("minimum", "El mínimo no puede ser mayor que el máximo.")
        cleaned["valid_from"] = cleaned.get("valid_from") or HISTORY_START
        valid_to = cleaned.get("valid_to")
        if valid_to and valid_to < cleaned["valid_from"]:
            self.add_error("valid_to", "La fecha final no puede ser anterior a la inicial.")
        return cleaned

    def limit_fields(self) -> dict:
        data = self.cleaned_data
        return {
            "analysis": data["analysis"],
            "product": data.get("product"),
            "minimum": data.get("minimum"),
            "maximum": data.get("maximum"),
            "text": (data.get("text") or "").strip() or None,
            "unit": (data.get("unit") or "").strip() or None,
            "valid_from": data["valid_from"],
            "valid_to": data.get("valid_to"),
        }
