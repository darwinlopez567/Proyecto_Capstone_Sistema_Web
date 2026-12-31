# Conexión de las columnas del Excel con los campos de la tabla SQL de la categoría.
# Si la categoría tiene tabla en el script de julio, cada columna elige uno de sus
# campos; si no, el nombre del campo se escribe a mano.

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from apps.structures.repositories import StructureRepository
from apps.structures.services.factory import powerbi_service
from apps.structures.services.powerbi_names import default_column_name
from apps.structures.services.powerbi_service import PowerBIError
from apps.structures.services.powerbi_views import view_name
from apps.structures.services.sql_fields import connect_columns, july_table
from core.models import Category

from .structures import can_configure


def _chosen_names(request, columns, fields) -> dict[int, str]:
    """Campo elegido por columna. «Sin campo» deja el nombre propio de la columna."""
    by_fold = {f.casefold(): f for f in fields}
    names = {}
    for column in columns:
        value = request.POST.get(f"col_{column.pk}", "")
        if not fields:
            names[column.pk] = value
        elif not value:
            names[column.pk] = default_column_name(column.name)
        elif value.strip().casefold() in by_fold:
            names[column.pk] = by_fold[value.strip().casefold()]
        else:
            raise PowerBIError(f"«{value}» no es un campo de la tabla SQL.")
    return names


@can_configure
def powerbi_names(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = StructureRepository().draft(category.pk)
    if draft is None:
        messages.info(request, "Abra un borrador para cambiar la conexión con SQL.")
        return redirect("structures:detail", category_id=category.pk)
    columns = list(StructureRepository().columns(draft))
    table = july_table(category)
    table_name, fields = table if table else ("", [])
    view = view_name(category)
    for column in columns:
        column.current_name = column.powerbi_name or default_column_name(column.name)
    if request.method == "POST":
        view = view if table else request.POST.get("view", "")
        try:
            names = _chosen_names(request, columns, fields)
            for column in columns:
                column.current_name = names[column.pk]
            powerbi_service().save(draft, request.user, view, names)
        except PowerBIError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, "Se guardó la conexión de las columnas con SQL.")
            return redirect("structures:draft", category_id=category.pk)
    current = {c.name: c.current_name for c in columns}
    connection = connect_columns(category, list(current), current)
    for column in columns:
        column.sql_field = connection.fields.get(column.name) if connection else None
    context = {
        "category": category,
        "draft": draft,
        "columns": columns,
        "view": view,
        "sql_table": table_name,
        "sql_fields": fields,
        "connected": sum(1 for c in columns if c.sql_field),
        "missing": sum(1 for c in columns if not c.sql_field),
        "unused": connection.unused if connection else [],
    }
    return render(request, "structures/powerbi_names.html", context)
