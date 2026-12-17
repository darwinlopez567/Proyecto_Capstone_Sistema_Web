from django.urls import path

from apps.structures import views

app_name = "structures"

urlpatterns = [
    path("catalogos/", views.catalog_list, name="catalogs_home"),
    path("catalogos/<slug:kind>/", views.catalog_list, name="catalogs"),
    path("catalogos/<slug:kind>/nuevo/", views.catalog_create, name="catalog_create"),
    path("catalogos/<slug:kind>/<int:pk>/editar/", views.catalog_edit, name="catalog_edit"),
    path("catalogos/<slug:kind>/<int:pk>/estado/", views.catalog_set_active, name="catalog_set_active"),
]
