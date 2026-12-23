# Estructuras por categoría (HU-08): consulta de la versión vigente y edición
# de columnas y análisis en un borrador que luego se publica.

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.structures.forms import AnalysisForm, ColumnForm, PublishForm, StructureSettingsForm
from apps.structures.models import Analysis, DataType, StructureColumn
from apps.structures.repositories import StructureRepository
from apps.structures.services.factory import structure_service
from apps.structures.services.powerbi_views import view_name
from apps.structures.services.structure_checks import index_columns
from apps.structures.services.structures import StructureError
from core.decorators import module_permission_required
from core.models import Category
from core.module_permissions import Action
from core.modules import Module

can_view = module_permission_required(Module.STRUCTURES)
can_configure = module_permission_required(Module.STRUCTURES, Action.CONFIGURE)


def _can_configure(request) -> bool:
    return request.user.has_module_permission(Module.STRUCTURES, Action.CONFIGURE)


@can_view
def structure_list(request):
    repository = StructureRepository()
    categories = list(repository.categories_overview())
    current = {c.pk: repository.current_version(c.pk) for c in categories}
    counts = repository.column_counts([v.pk for v in current.values() if v])
    for category in categories:
        category.current = current[category.pk]
        category.columns = counts.get(category.current.pk, {}) if category.current else {}
    stats = {
        "categories": sum(1 for c in categories if c.is_active),
        "with_structure": sum(1 for c in categories if c.current),
        "drafts": sum(1 for c in categories if c.draft_count),
        "without": sum(1 for c in categories if c.is_active and not c.current),
    }
    context = {"categories": categories, "stats": stats, "can_configure": _can_configure(request)}
    return render(request, "structures/index.html", context)


@can_view
def structure_detail(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    repository = StructureRepository()
    version = repository.current_version(category.pk)
    context = {
        "category": category,
        "version": version,
        "columns": repository.columns(version) if version else [],
        "analyses": repository.analyses(category.pk, only_active=False),
        "draft": repository.draft(category.pk),
        "versions": repository.history(category.pk),
        "latest": None if version else repository.latest_published(category.pk),
        "can_configure": _can_configure(request),
        "powerbi_view": view_name(category),
        "index_columns": index_columns(category, repository.columns(version)) if version else [],
    }
    return render(request, "structures/detail.html", context)


@require_POST
@can_configure
def draft_open(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    try:
        draft = structure_service().open_draft(category, request.user)
    except StructureError as error:
        messages.error(request, str(error))
        return redirect("structures:detail", category_id=category.pk)
    if not StructureRepository().columns(draft).exists():
        return redirect("structures:column_import", category_id=category.pk)
    return redirect("structures:draft", category_id=category.pk)


def _draft_or_redirect(request, category):
    draft = StructureRepository().draft(category.pk)
    if draft is None:
        messages.info(request, "No hay un borrador abierto para esta categoría.")
    return draft


@can_configure
def draft_detail(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = _draft_or_redirect(request, category)
    if draft is None:
        return redirect("structures:detail", category_id=category.pk)
    service = structure_service()
    data = request.POST if request.method == "POST" else None
    initial = {"sheet_name": draft.sheet_name, "header_row": draft.header_row}
    settings_form = StructureSettingsForm(data, initial=initial)
    if settings_form.is_valid():
        service.save_settings(draft, request.user, **settings_form.cleaned_data)
        messages.success(request, "Se guardó la configuración de lectura del archivo.")
        return redirect("structures:draft", category_id=category.pk)
    repository = StructureRepository()
    context = {
        "category": category,
        "draft": draft,
        "current": repository.current_version(category.pk),
        "columns": repository.columns(draft),
        "analyses": repository.analyses(category.pk, only_active=False),
        "settings_form": settings_form,
        "publish_form": PublishForm(initial={"notes": draft.notes}),
        "review": service.review(draft),
        "data_types": DataType.choices,
        "index_columns": index_columns(category, repository.columns(draft)),
        "column_form": ColumnForm(),
    }
    return render(request, "structures/draft.html", context)


@require_POST
@can_configure
def draft_publish(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = _draft_or_redirect(request, category)
    if draft is None:
        return redirect("structures:detail", category_id=category.pk)
    form = PublishForm(request.POST)
    notes = form.cleaned_data["notes"] if form.is_valid() else ""
    try:
        structure_service().publish(draft, request.user, notes)
    except StructureError as error:
        messages.error(request, str(error))
        return redirect("structures:draft", category_id=category.pk)
    messages.success(
        request, f"Se publicó la versión {draft.number}; las próximas cargas de {category.name} la usarán."
    )
    return redirect("structures:detail", category_id=category.pk)


@require_POST
@can_configure
def draft_discard(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = _draft_or_redirect(request, category)
    if draft is not None:
        structure_service().discard(draft, request.user)
        messages.info(request, "Se descartó el borrador; la versión vigente no cambió.")
    return redirect("structures:detail", category_id=category.pk)


def _column_view(request, category, draft, column=None):
    data = request.POST if request.method == "POST" else None
    initial = {}
    if column is not None:
        initial = {
            "name": column.name,
            "data_type": column.data_type,
            "role": column.role,
            "required": column.required,
        }
    form = ColumnForm(data, initial=initial)
    if form.is_valid():
        service = structure_service()
        try:
            if column is None:
                service.add_column(draft, request.user, **form.cleaned_data)
            else:
                service.update_column(column, request.user, **form.cleaned_data)
        except StructureError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, f"Se guardó la columna «{form.cleaned_data['name']}».")
            return redirect("structures:draft", category_id=category.pk)
    context = {"category": category, "draft": draft, "column": column, "form": form}
    return render(request, "structures/column_form.html", context)


@can_configure
def column_create(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = _draft_or_redirect(request, category)
    if draft is None:
        return redirect("structures:detail", category_id=category.pk)
    return _column_view(request, category, draft)


@require_POST
@can_configure
def column_types(request, category_id):
    """Cambia el tipo de dato de todas las columnas marcadas en el borrador."""
    category = get_object_or_404(Category, pk=category_id)
    draft = _draft_or_redirect(request, category)
    if draft is None:
        return redirect("structures:detail", category_id=category.pk)
    ids = [int(value) for value in request.POST.getlist("column") if value.isdecimal()]
    data_type = request.POST.get("data_type")
    if not ids or data_type not in DataType.values:
        messages.error(request, "Marque las columnas y elija el tipo de dato.")
    else:
        structure_service().set_data_type(draft, request.user, ids, data_type)
        messages.success(
            request, f"Las columnas marcadas ({len(ids)}) son de tipo {DataType(data_type).label}."
        )
    return redirect(f"{reverse('structures:draft', args=[category.pk])}#columnas")


def _draft_column(pk):
    return get_object_or_404(
        StructureColumn.objects.select_related("version__category"), pk=pk, version__published_at__isnull=True
    )


@can_configure
def column_edit(request, pk):
    column = _draft_column(pk)
    return _column_view(request, column.version.category, column.version, column)


@require_POST
@can_configure
def column_delete(request, pk):
    column = _draft_column(pk)
    category_id = column.version.category_id
    structure_service().delete_column(column, request.user)
    messages.info(request, f"Se quitó la columna «{column.name}» del borrador.")
    return redirect("structures:draft", category_id=category_id)


@require_POST
@can_configure
def column_move(request, pk):
    column = _draft_column(pk)
    structure_service().move_column(column, -1 if request.POST.get("direction") == "up" else 1)
    url = reverse("structures:draft", args=[column.version.category_id])
    return redirect(f"{url}#columna-{column.pk}")


def _back_to(request, category_id):
    # Las acciones sobre análisis vuelven al borrador si se hicieron desde allí.
    target = "structures:draft" if request.POST.get("next") == "draft" else "structures:detail"
    return redirect(target, category_id=category_id)


def _analysis_columns(category):
    repository = StructureRepository()
    version = repository.draft(category.pk) or repository.current_version(category.pk)
    columns = list(repository.columns(version)) if version else []
    names = [c.name for c in columns]
    compliance = [c.name for c in columns if c.data_type == DataType.COMPLIANCE]
    return names, compliance


def _analysis_view(request, category, analysis=None):
    names, compliance = _analysis_columns(category)
    initial = {}
    if analysis is not None:
        initial = {
            "name": analysis.name,
            "unit": analysis.unit,
            "result_column": analysis.result_column,
            "compliance_column": analysis.compliance_column,
        }
        # Conserva la columna actual aunque ya no exista, para que se vea qué hay que corregir.
        names = list(dict.fromkeys([*names, *filter(None, [analysis.result_column])]))
        compliance = list(dict.fromkeys([*compliance, *filter(None, [analysis.compliance_column])]))
    data = request.POST if request.method == "POST" else None
    form = AnalysisForm(data, initial=initial, column_names=names, compliance_names=compliance)
    if form.is_valid():
        try:
            structure_service().save_analysis(analysis, category, request.user, **form.cleaned_data)
        except StructureError as error:
            form.add_error("name", str(error))
        else:
            messages.success(request, f"Se guardó el análisis «{form.cleaned_data['name']}».")
            return _back_to(request, category.pk)
    context = {"category": category, "analysis": analysis, "form": form, "next": request.GET.get("next", "")}
    return render(request, "structures/analysis_form.html", context)


@can_configure
def analysis_create(request, category_id):
    return _analysis_view(request, get_object_or_404(Category, pk=category_id))


@can_configure
def analysis_edit(request, pk):
    analysis = get_object_or_404(Analysis.objects.select_related("category"), pk=pk)
    return _analysis_view(request, analysis.category, analysis)


@require_POST
@can_configure
def analysis_set_active(request, pk):
    analysis = get_object_or_404(Analysis.objects.select_related("category"), pk=pk)
    active = request.POST.get("active") == "1"
    structure_service().set_analysis_active(analysis, request.user, active)
    state = "activó" if active else "desactivó"
    messages.success(request, f"Se {state} el análisis «{analysis.name}».")
    return _back_to(request, analysis.category_id)
