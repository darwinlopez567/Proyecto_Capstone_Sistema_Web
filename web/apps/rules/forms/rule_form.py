# Formulario de una regla: los parámetros cambian según el tipo elegido; en la
# pantalla solo se ve el grupo de campos del tipo seleccionado.

from django import forms

from apps.rules.models import Severity
from apps.rules.rule_types import PAIR, RULE_TYPES, get_type, validate_rule
from core.forms import StyledFormMixin


def field_name(code: str, param: str) -> str:
    return f"{code}__{param}"


def _type_choices():
    groups: dict[str, list] = {}
    for rule_type in RULE_TYPES:
        groups.setdefault(rule_type.group, []).append((rule_type.code, rule_type.label))
    return [("", "Elija un tipo de regla"), *groups.items()]


def _param_field(param, columns: list[str]) -> forms.Field:
    common = {"label": param.label, "required": False, "help_text": param.help}
    if param.kind == "number":
        return forms.FloatField(**common)
    if param.kind == "bool":
        return forms.BooleanField(**common)
    if param.kind == "list":
        return forms.CharField(widget=forms.Textarea(attrs={"rows": 4}), **common)
    if param.kind == "choice":
        empty = [] if param.required else [("", "—")]
        return forms.ChoiceField(choices=[*empty, *param.choices], **common)
    if param.kind == "column":
        return forms.ChoiceField(choices=[("", "Automática"), *((c, c) for c in columns)], **common)
    return forms.CharField(max_length=200, **common)


def _to_param(param, value):
    if param.kind == "number":
        return None if value is None else (int(value) if float(value).is_integer() else value)
    if param.kind == "list":
        return [v.strip() for v in (value or "").replace(",", "\n").splitlines() if v.strip()]
    if param.kind == "bool":
        return bool(value)
    return (value or "").strip() or None


def _to_initial(param, value):
    if param.kind == "list":
        return "\n".join(str(v) for v in value or [])
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return value


class RuleForm(StyledFormMixin, forms.Form):
    rule_type = forms.ChoiceField(label="Tipo de regla", choices=_type_choices)
    columns = forms.MultipleChoiceField(label="Columnas", required=False, widget=forms.CheckboxSelectMultiple)
    column_a = forms.ChoiceField(label="Columna A", required=False)
    column_b = forms.ChoiceField(label="Columna B", required=False)
    severity = forms.ChoiceField(
        label="Severidad", choices=Severity.choices, initial=Severity.ERROR, widget=forms.RadioSelect
    )
    message = forms.CharField(
        label="Mensaje para la planta",
        max_length=300,
        required=False,
        help_text="Aparece en el archivo de errores. Vacío: el sistema escribe uno automático.",
    )

    def __init__(self, *args, columns: list[str], rule=None, **kwargs):
        if rule is not None and "initial" not in kwargs:
            kwargs["initial"] = self._initial(rule)
        super().__init__(*args, **kwargs)
        self.available = columns
        choices = [(c, c) for c in columns]
        self.fields["columns"].choices = choices
        self.fields["column_a"].choices = [("", "Elija la columna A"), *choices]
        self.fields["column_b"].choices = [("", "Elija la columna B"), *choices]
        for rule_type in RULE_TYPES:
            for param in rule_type.params:
                field = _param_field(param, columns)
                self.fields[field_name(rule_type.code, param.name)] = field
        self._style_new_fields()

    def _style_new_fields(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput | forms.CheckboxSelectMultiple | forms.RadioSelect):
                continue
            if "form-control" not in widget.attrs.get("class", ""):
                widget.attrs["class"] = f"{widget.attrs.get('class', '')} form-control".strip()

    @staticmethod
    def _initial(rule) -> dict:
        rule_type = get_type(rule.rule_type)
        initial = {"rule_type": rule.rule_type, "severity": rule.severity, "message": rule.message}
        if rule_type and rule_type.columns == PAIR:
            initial["column_a"], initial["column_b"] = (list(rule.columns) + ["", ""])[:2]
        else:
            initial["columns"] = list(rule.columns)
        for param in rule_type.params if rule_type else ():
            initial[field_name(rule.rule_type, param.name)] = _to_initial(param, rule.params.get(param.name))
        return initial

    def param_groups(self):
        """Campos de parámetros agrupados por tipo, para mostrarlos en la plantilla."""
        return [(t, [self[field_name(t.code, p.name)] for p in t.params]) for t in RULE_TYPES if t.params]

    def _params(self, rule_type) -> dict:
        params = {}
        for param in rule_type.params:
            value = _to_param(param, self.cleaned_data.get(field_name(rule_type.code, param.name)))
            if value is not None and value is not False and value != "" and value != []:
                params[param.name] = value
        if rule_type.code == "condicional":
            for key, value_key in (("si_condicion", "si_valor"), ("entonces_condicion", "entonces_valor")):
                if params.get(key) == "en_lista" and isinstance(params.get(value_key), str):
                    params[value_key] = [v.strip() for v in params[value_key].split(",") if v.strip()]
        return params

    def clean(self):
        cleaned = super().clean()
        rule_type = get_type(cleaned.get("rule_type") or "")
        if rule_type is None:
            return cleaned
        if rule_type.columns == PAIR:
            columns = [cleaned.get("column_a"), cleaned.get("column_b")]
            if not all(columns):
                self.add_error(None, "Elija la columna A y la columna B.")
                return cleaned
        else:
            columns = list(cleaned.get("columns") or [])
        params = self._params(rule_type)
        for error in validate_rule(rule_type.code, columns, params, self.available):
            self.add_error(None, error)
        self.rule_data = {
            "rule_type": rule_type.code,
            "columns": columns,
            "params": params,
            "severity": cleaned.get("severity") or Severity.ERROR,
            "message": (cleaned.get("message") or "").strip(),
        }
        return cleaned
