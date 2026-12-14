# Páginas de error propias del sistema.

from django.shortcuts import render

ERRORS = {
    400: ("Solicitud no válida", "No pudimos procesar la solicitud. Revise los datos e intente de nuevo."),
    403: ("Acceso denegado", "Su usuario no tiene permiso para ver esta página."),
    404: ("Página no encontrada", "La dirección que busca no existe o fue movida."),
    500: ("Error del sistema", "Ocurrió un problema inesperado. Intente de nuevo en unos minutos."),
}


def _render(request, status, title=None, message=None):
    default_title, default_message = ERRORS[status]
    context = {"status": status, "title": title or default_title, "message": message or default_message}
    return render(request, "errors/error.html", context, status=status)


def bad_request(request, exception=None):
    return _render(request, 400)


def permission_denied(request, exception=None):
    return _render(request, 403)


def page_not_found(request, exception=None):
    return _render(request, 404)


def server_error(request):
    return _render(request, 500)


def csrf_failure(request, reason=""):
    return _render(
        request,
        403,
        "La sesión del formulario expiró",
        "Por seguridad, el formulario dejó de ser válido. Vuelva a cargar la página e intente otra vez.",
    )
