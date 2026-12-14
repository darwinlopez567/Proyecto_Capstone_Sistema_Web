# Vistas de inicio y cierre de sesión. La lógica está en AuthenticationService.

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_not_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.access.forms import LoginForm
from apps.access.services import LoginStatus
from apps.access.services.factory import authentication_service

BACKEND = "django.contrib.auth.backends.ModelBackend"
LOCKED_EMAIL_KEY = "locked_email"


def _next_url(request):
    target = request.POST.get("next") or request.GET.get("next")
    if target and url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()):
        return target
    return None


@login_not_required
@never_cache
def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = LoginForm(request.POST or None)
    context = {"form": form, "next": _next_url(request) or ""}
    if request.method == "POST" and form.is_valid():
        result = authentication_service().authenticate(
            form.cleaned_data["email"], form.cleaned_data["password"]
        )
        if result.status is LoginStatus.OK:
            login(request, result.user, backend=BACKEND)
            return redirect(_next_url(request) or "home")
        if result.status is LoginStatus.LOCKED:
            request.session[LOCKED_EMAIL_KEY] = result.user.email
            return redirect("access:locked")
        context.update(result=result, status=result.status.value)
    return render(request, "access/login.html", context)


@require_POST
def logout_view(request):
    inactivity = request.POST.get("motivo") == "inactividad"
    authentication_service().logout(request.user, "cierre_por_inactividad" if inactivity else "cierre_sesion")
    logout(request)
    if inactivity:
        messages.info(request, "Su sesión se cerró por inactividad. Ingrese nuevamente.")
    else:
        messages.success(request, "Cerró sesión correctamente.")
    return redirect("access:login")


@require_POST
def keep_alive(request):
    return JsonResponse({"status": "ok"})
