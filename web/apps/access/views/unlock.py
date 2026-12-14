# Pantalla de cuenta bloqueada con la solicitud de desbloqueo al administrador.

from django.contrib.auth.decorators import login_not_required
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache

from apps.access.forms import UnlockRequestForm
from apps.access.repositories import AccountRepository
from apps.access.services.factory import unlock_service

from .login import LOCKED_EMAIL_KEY


@login_not_required
@never_cache
def locked(request):
    email = request.session.get(LOCKED_EMAIL_KEY)
    user = AccountRepository().get_by_email(email) if email else None
    if user is None or not user.is_locked:
        request.session.pop(LOCKED_EMAIL_KEY, None)
        return redirect("access:login")
    service = unlock_service()
    form = UnlockRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        service.request_unlock(user, form.cleaned_data["reason"])
        return redirect("access:locked")
    context = {"form": form, "email": user.email, "pending": service.pending_request(user)}
    return render(request, "access/locked.html", context)
