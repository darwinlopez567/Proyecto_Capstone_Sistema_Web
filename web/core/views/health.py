# Endpoint de salud para Docker y las pruebas de humo del despliegue.

from django.contrib.auth.decorators import login_not_required
from django.http import JsonResponse


@login_not_required
def health(request):
    return JsonResponse({"status": "ok", "service": "web"})
