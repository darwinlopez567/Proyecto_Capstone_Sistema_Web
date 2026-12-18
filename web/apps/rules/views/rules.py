# Reglas de validación por categoría (HU-11, HU-12, HU-13): consulta de la
# versión vigente y edición en un borrador que luego se publica.

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.rules.forms import PublishForm
from apps.rules.repositories import LimitRepository, RuleRepository
from apps.rules.services.factory import rule_service
from apps.rules.services.rules import RuleError
from apps.structures.repositories import StructureRepository
from core.models import Category

from .helpers import can_configure, can_view, draft_or_message, rule_rows, user_can_configure


@can_view
def rule_list(request):
    repository = RuleRepository()
    structures = StructureRepository()
    categories = list(repository.categories_overview())
    current = {c.pk: repository.current_version(c.pk) for c in categories}
    counts = repository.rule_counts([v.pk for v in current.values() if v])
    for category in categories:
        category.current = current[category.pk]
        category.rules = counts.get(category.current.pk, {}) if category.current else {}
        category.has_structure = structures.current_version(category.pk) is not None
    stats = {
        "with_rules": sum(1 for c in categories if c.current),
        "rules": sum(c.rules.get("total", 0) for c in categories),
        "drafts": sum(1 for c in categories if c.draft_count),
        "without": sum(1 for c in categories if c.is_active and not c.current),
    }
    context = {"categories": categories, "stats": stats, "can_configure": user_can_configure(request)}
    return render(request, "rules/index.html", context)


@can_view
def rule_detail(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    repository = RuleRepository()
    version = repository.current_version(category.pk)
    review = rule_service().review(version) if version else None
    context = {
        "category": category,
        "version": version,
        "rules": rule_rows(repository.rules(version), review.broken) if version else [],
        "review": review,
        "draft": repository.draft(category.pk),
        "versions": repository.history(category.pk),
        "latest": None if version else repository.latest_published(category.pk),
        "has_structure": StructureRepository().current_version(category.pk) is not None,
        "limit_count": LimitRepository().limits(category.pk).count(),
        "can_configure": user_can_configure(request),
    }
    return render(request, "rules/detail.html", context)


@require_POST
@can_configure
def draft_open(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    try:
        rule_service().open_draft(category, request.user)
    except RuleError as error:
        messages.error(request, str(error))
        return redirect("rules:detail", category_id=category.pk)
    return redirect("rules:draft", category_id=category.pk)


@can_configure
def draft_detail(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = draft_or_message(request, category)
    if draft is None:
        return redirect("rules:detail", category_id=category.pk)
    service = rule_service()
    review = service.review(draft)
    context = {
        "category": category,
        "draft": draft,
        "current": RuleRepository().current_version(category.pk),
        "rules": rule_rows(RuleRepository().rules(draft), review.broken),
        "review": review,
        "publish_form": PublishForm(initial={"notes": draft.notes}),
        "limit_count": LimitRepository().limits(category.pk).count(),
    }
    return render(request, "rules/draft.html", context)


@require_POST
@can_configure
def draft_publish(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = draft_or_message(request, category)
    if draft is None:
        return redirect("rules:detail", category_id=category.pk)
    form = PublishForm(request.POST)
    notes = form.cleaned_data["notes"] if form.is_valid() else ""
    try:
        rule_service().publish(draft, request.user, notes)
    except RuleError as error:
        messages.error(request, str(error))
        return redirect("rules:draft", category_id=category.pk)
    messages.success(
        request, f"Se publicó la versión {draft.number}: las próximas cargas usarán estas reglas."
    )
    return redirect("rules:detail", category_id=category.pk)


@require_POST
@can_configure
def draft_discard(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = draft_or_message(request, category)
    if draft is not None:
        rule_service().discard(draft, request.user)
        messages.success(request, "Se descartó el borrador. Las reglas vigentes no cambiaron.")
    return redirect("rules:detail", category_id=category.pk)
