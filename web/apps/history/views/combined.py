# Descarga del Excel combinado de una categoría, solo para el administrador (HU-25).

from django.http import FileResponse
from django.shortcuts import render
from django.utils import timezone

from apps.history.forms import CombinedForm
from apps.history.services import CombinedNotAvailableError
from apps.history.services.factory import combined_service
from core.decorators import role_required
from core.infrastructure import XLSX_CONTENT_TYPE
from core.permissions import Role


@role_required(Role.ADMIN)
def combined(request):
    form = CombinedForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            file = combined_service().build(data["category"], data["start"], data["end"], request.user)
        except CombinedNotAvailableError as error:
            form.add_error("category", str(error))
        else:
            name = f"{data['category'].name} combinado {timezone.localdate():%Y-%m-%d}.xlsx"
            return FileResponse(file, as_attachment=True, filename=name, content_type=XLSX_CONTENT_TYPE)
    return render(request, "history/combined.html", {"form": form})
