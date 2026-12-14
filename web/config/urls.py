# Rutas raíz: cada módulo registra las suyas en su propio urls.py.

from django.contrib import admin
from django.urls import include, path

from config.error_handlers import handler400, handler403, handler404, handler500  # noqa: F401
from config.module_urls import module_patterns

urlpatterns = [path("admin/", admin.site.urls), path("", include("core.urls")), *module_patterns()]
