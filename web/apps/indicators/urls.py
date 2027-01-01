from django.urls import path

from apps.indicators import views

app_name = "indicators"

urlpatterns = [
    path("", views.process, name="index"),
    path("proceso/", views.process, name="process"),
    path("resultado/", views.result, name="result"),
    path("impacto/", views.impact, name="impact"),
    path("configuracion/", views.indicator_settings, name="settings"),
]
