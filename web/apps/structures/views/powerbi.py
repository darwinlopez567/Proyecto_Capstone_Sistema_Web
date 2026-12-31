# Nombres que usa el tablero de Power BI: la vista de la categoría y el nombre
# de cada columna, editados todos a la vez desde el borrador.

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


@can_configure
def powerbi_names(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    draft = StructureRepository().draft(category.pk)
    if draft is None:
        messages.info(request, "Abra un borrador para cambiar los nombres de Power BI.")
        return redirect("structures:detail", category_id=category.pk)
    columns = list(StructureRepository().columns(draft))
    view = view_name(category)
    for column in columns:
        column.current_name = column.powerbi_name or default_column_name(column.name)
    if request.method == "POST":
        view = request.POST.get("view", "")
        names = {c.pk: request.POST.get(f"col_{c.pk}", "") for c in columns}
        for column in columns:
            column.current_name = names[column.pk]
        try:
            powerbi_service().save(draft, request.user, view, names)
        except PowerBIError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, "Se guardaron los nombres para Power BI.")
            return redirect("structures:draft", category_id=category.pk)
    table = july_table(category)
    connection = connect_columns(
        category, [c.name for c in columns], {c.name: c.current_name for c in columns}
    )
    for column in columns:
        column.sql_field = connection.fields.get(column.name) if connection else None
    context = {
        "category": category,
        "draft": draft,
        "columns": columns,
        "view": view,
        "sql_table": table[0] if table else "",
        "sql_fields": table[1] if table else [],
    }
    return render(request, "structures/powerbi_names.html", context)
