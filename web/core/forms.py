# Aplica las clases de estilo del sistema a los campos de un formulario.

from django import forms


class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxSelectMultiple | forms.CheckboxInput):
                continue
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} form-control".strip()
