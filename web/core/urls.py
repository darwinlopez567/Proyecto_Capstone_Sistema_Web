from django.urls import path

from core.views import health

urlpatterns = [path("salud/", health, name="health")]
