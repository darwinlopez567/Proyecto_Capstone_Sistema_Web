# Armar o actualizar el borrador de una estructura desde un Excel de ejemplo
# (HU-09): primero se muestra qué se leyó y luego se aplica al borrador.

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.structures.forms import HeaderImportForm
from apps.structures.models import ColumnRole, DataType
from apps.structures.repositories import StructureRepository
from apps.structures.services.factory import structure_service
from apps.structures.services.header_import import (
    HeaderReadError,
    compare_with_columns,
    detected_analyses,
    detected_columns,
    read_headers,
)
from apps.structures.services.structures import StructureError
from core.models import Category

from .structures import can_configure

SESSION_KEY = "structure_import"


def _draft(request, category):
    draft = StructureRepository().draft(category.pk)
    if draft is None:
        messages.info(request, "Abra primero un borrador para cargar columnas desde Excel.")
    return draft


def _preview_context(category, draft, data):
    repository = StructureRepository()
    existing = list(repository.columns(draft))
    changes = compare_with_columns(existing, data["columns"])
    current = {c.name.casefold(): c for c in existing}
    renamed = {new: old for old, new in changes["suggestions"].items()}
    types, roles = dict(DataType.choices), dict(ColumnRole.choices)
    rows = []
    for column in data["columns"]:
        source = current.get(column["name"].casefold())
        rows.append(
            {
                **column,
                "status": "kept" if source else ("renamed" if column["name"] in renamed else "new"),
                "renamed_from": renamed.get(column["name"]),
                "type_label": types[source.data_type if source else column["data_type"]],
                "role_label": roles.get(source.role if source else column["role"], ""),
                "required": source.required if source else column["required"],
            }
        )
    existing_analyses = {a.name.casefold() for a in repository.analyses(category.pk, only_active=False)}
    suggested = changes["suggestions"]
    return {
        "category": category,
        "draft": draft,
        "data": data,
        "rows": rows,
        "changes": changes,
        "suggestions": list(suggested.items()),
        "new_only": [n for n in changes["new"] if n not in renamed],
        "removed_only": [n for n in changes["removed"] if n not in suggested],
        "analyses": detected_analyses(data["columns"], existing_analyses, skip=set(renamed)),
    }


@can_configure
def column_import(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = _draft(request, category)
    if draft is None:
        return redirect("structures:detail", category_id=category.pk)
    initial = {"sheet_name": draft.sheet_name, "header_row": draft.header_row}
    form = HeaderImportForm(request.POST or None, request.FILES or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        settings = {key: form.cleaned_data[key] for key in ("sheet_name", "header_row")}
        try:
            headers = read_headers(form.cleaned_data["file"], **settings)
        except HeaderReadError as error:
            form.add_error("file", str(error))
        else:
            data = {
                "file_name": form.cleaned_data["file"].name,
                "sheet_name": headers.sheet_name,
                "sheets": headers.sheets,
                "header_row": settings["header_row"],
                "keep_sheet": bool(settings["sheet_name"]),
                "warnings": headers.warnings,
                "columns": detected_columns(headers),
            }
            request.session[SESSION_KEY] = {"category_id": category.pk, "draft_id": draft.pk, **data}
            return render(request, "structures/import_preview.html", _preview_context(category, draft, data))
    context = {"category": category, "draft": draft, "form": form}
    return render(request, "structures/import_form.html", context)


@require_POST
@can_configure
def column_import_apply(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = _draft(request, category)
    if draft is None:
        return redirect("structures:detail", category_id=category.pk)
    data = request.session.get(SESSION_KEY)
    if not data or data["category_id"] != category.pk or data["draft_id"] != draft.pk:
        messages.error(request, "La lectura del archivo expiró. Vuelva a subir el Excel.")
        return redirect("structures:column_import", category_id=category.pk)
    context = _preview_context(category, draft, data)
    chosen = set(request.POST.getlist("rename"))
    renames = {old: new for index, (old, new) in enumerate(context["suggestions"]) if str(index) in chosen}
    picked = set(request.POST.getlist("analysis"))
    analyses = [a for index, a in enumerate(context["analyses"]) if str(index) in picked]
    sheet_name = data["sheet_name"] if data["keep_sheet"] else None
    settings = {"sheet_name": sheet_name, "header_row": data["header_row"]}
    try:
        result = structure_service().import_columns(
            draft, request.user, data["columns"], renames, settings, analyses
        )
    except StructureError as error:
        messages.error(request, str(error))
        return redirect("structures:draft", category_id=category.pk)
    del request.session[SESSION_KEY]
    text = f"Se cargaron {len(data['columns'])} columnas desde «{data['file_name']}»."
    if result["analyses"]:
        text += f" Se crearon {len(result['analyses'])} análisis."
    messages.success(request, text + " Revise el tipo, el rol y si son obligatorias antes de publicar.")
    return redirect("structures:draft", category_id=category.pk)
