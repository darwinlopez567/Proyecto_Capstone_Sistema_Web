"""Endpoint de salud para Docker y las pruebas de humo del despliegue."""

from django.http import JsonResponse


def health(request):
    return JsonResponse({"status": "ok", "service": "web"})
