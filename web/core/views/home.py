# Página de inicio después de ingresar.

from django.shortcuts import render

from core.menu import build_menu


def home(request):
    shortcuts = [item for section in build_menu(request.user.role, "") for item in section["items"]]
    shortcuts = [item for item in shortcuts if item["url"] != request.path]
    return render(request, "core/home.html", {"shortcuts": shortcuts})
