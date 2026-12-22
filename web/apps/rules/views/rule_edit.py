# Alta, edición, activación y eliminación de una regla dentro del borrador.

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.rules.forms import RuleForm
from apps.rules.models import Rule
from apps.rules.rule_types import RULE_TYPES
from apps.rules.services.factory import rule_service
from apps.rules.services.rules import RuleError
from core.models import Category

from .helpers import can_configure, draft_or_message


def _rule_form(request, category, draft, rule=None):
    service = rule_service()
    columns = service.columns(category.pk)
    catalogs = service.catalogs(category.pk)
    data = request.POST if request.method == "POST" else None
    form = RuleForm(data, columns=columns, rule=rule, catalogs=catalogs)
    if form.is_valid():
        try:
            service.save_rule(rule, draft, request.user, **form.rule_data)
        except RuleError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, "Se guardó la regla en el borrador.")
            return redirect("rules:draft", category_id=category.pk)
    types = {t.code: {"columns": t.columns, "help": t.help} for t in RULE_TYPES}
    context = {
        "category": category,
        "draft": draft,
        "form": form,
        "rule": rule,
        "rule_types": types,
        "catalogs": catalogs,
    }
    return render(request, "rules/rule_form.html", context)


@can_configure
def rule_create(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = draft_or_message(request, category)
    if draft is None:
        return redirect("rules:detail", category_id=category.pk)
    return _rule_form(request, category, draft)


def _draft_rule(request, pk):
    rule = get_object_or_404(Rule.objects.select_related("version__category"), pk=pk)
    if not rule.version.is_draft:
        messages.error(request, "Las reglas de una versión publicada no se modifican: abra un borrador.")
        return rule, False
    return rule, True


@can_configure
def rule_edit(request, pk):
    rule, editable = _draft_rule(request, pk)
    if not editable:
        return redirect("rules:detail", category_id=rule.version.category_id)
    return _rule_form(request, rule.version.category, rule.version, rule)


@require_POST
@can_configure
def rule_toggle(request, pk):
    rule, editable = _draft_rule(request, pk)
    if editable:
        try:
            rule_service().set_active(rule, request.user, not rule.is_active)
        except RuleError as error:
            messages.error(request, str(error))
    return redirect("rules:draft", category_id=rule.version.category_id)


@require_POST
@can_configure
def rule_delete(request, pk):
    rule, editable = _draft_rule(request, pk)
    if editable:
        rule_service().delete_rule(rule, request.user)
        messages.success(request, "Se quitó la regla del borrador.")
    return redirect("rules:draft", category_id=rule.version.category_id)
