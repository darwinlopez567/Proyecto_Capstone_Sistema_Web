# Datos que todas las plantillas necesitan: menú por rol y tiempos de sesión.

from django.conf import settings

from core.menu import build_menu
from core.session import session_timeout_seconds, session_warning_seconds


def layout(request):
    data = {"site_name": settings.SITE_NAME}
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        data["menu"] = build_menu(user.role, request.path)
        data["session_timeout"] = session_timeout_seconds()
        data["session_warning"] = session_warning_seconds()
    return data
