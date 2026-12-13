"""Rutas raíz: cada módulo registra las suyas en su propio urls.py."""

from django.contrib import admin
from django.urls import include, path

from config.module_urls import module_patterns

urlpatterns = [path("admin/", admin.site.urls), path("", include("core.urls"))]
urlpatterns += module_patterns()
