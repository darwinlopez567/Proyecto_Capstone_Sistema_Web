from django import forms

from core.forms import StyledFormMixin

from .limit_form import LimitForm
from .rule_form import RuleForm


class PublishForm(StyledFormMixin, forms.Form):
    notes = forms.CharField(
        label="Descripción del cambio",
        max_length=300,
        required=False,
        help_text="Por ejemplo: se agrega la coherencia C/NC de aflatoxina.",
    )


__all__ = ["LimitForm", "PublishForm", "RuleForm"]
