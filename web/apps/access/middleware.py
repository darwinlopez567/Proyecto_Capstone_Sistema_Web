# Cierre de sesión por inactividad y cambio obligatorio de la contraseña temporal.

import time

from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect
from django.urls import reverse

from apps.access.services.factory import authentication_service
from core.session import session_timeout_seconds

SESSION_KEY = "last_activity"


class InactivityTimeoutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            now = int(time.time())
            last = request.session.get(SESSION_KEY, now)
            if now - last > session_timeout_seconds():
                authentication_service().logout(request.user, "cierre_por_inactividad")
                logout(request)
                messages.info(request, "Su sesión se cerró por inactividad. Ingrese nuevamente.")
                return redirect("access:login")
            request.session[SESSION_KEY] = now
        return self.get_response(request)


class PasswordChangeRequiredMiddleware:
    """No deja usar el sistema hasta cambiar la contraseña temporal."""

    allowed = ("access:password_change", "access:logout", "access:keep_alive")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated and user.must_change_password and not self._is_allowed(request.path):
            return redirect("access:password_change")
        return self.get_response(request)

    def _is_allowed(self, path):
        return path in {reverse(name) for name in self.allowed}
