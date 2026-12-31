from django.urls import path

from apps.structures import views

app_name = "structures"

urlpatterns = [
    path("", views.structure_list, name="index"),
    path("<int:category_id>/", views.structure_detail, name="detail"),
    path("<int:category_id>/editar/", views.draft_open, name="draft_open"),
    path("<int:category_id>/borrador/", views.draft_detail, name="draft"),
    path("<int:category_id>/borrador/publicar/", views.draft_publish, name="draft_publish"),
    path("<int:category_id>/borrador/descartar/", views.draft_discard, name="draft_discard"),
    path("<int:category_id>/borrador/columnas/nueva/", views.column_create, name="column_create"),
    path("<int:category_id>/borrador/columnas/tipo/", views.column_types, name="column_types"),
    path("<int:category_id>/borrador/importar/", views.column_import, name="column_import"),
    path("<int:category_id>/borrador/conexion-sql/", views.powerbi_names, name="powerbi_names"),
    path(
        "<int:category_id>/borrador/importar/aplicar/", views.column_import_apply, name="column_import_apply"
    ),
    path("<int:category_id>/desactivar/", views.structure_deactivate, name="deactivate"),
    path("<int:category_id>/versiones/<int:number>/", views.version_detail, name="version"),
    path(
        "<int:category_id>/versiones/<int:number>/activar/", views.version_activate, name="version_activate"
    ),
    path("<int:category_id>/versiones/<int:number>/copiar/", views.version_copy, name="version_copy"),
    path("columnas/<int:pk>/editar/", views.column_edit, name="column_edit"),
    path("columnas/<int:pk>/quitar/", views.column_delete, name="column_delete"),
    path("columnas/<int:pk>/mover/", views.column_move, name="column_move"),
    path("<int:category_id>/analisis/nuevo/", views.analysis_create, name="analysis_create"),
    path("analisis/<int:pk>/editar/", views.analysis_edit, name="analysis_edit"),
    path("analisis/<int:pk>/estado/", views.analysis_set_active, name="analysis_set_active"),
    path("catalogos/", views.catalog_list, name="catalogs_home"),
    path("catalogos/<slug:kind>/", views.catalog_list, name="catalogs"),
    path("catalogos/<slug:kind>/nuevo/", views.catalog_create, name="catalog_create"),
    path("catalogos/<slug:kind>/<int:pk>/editar/", views.catalog_edit, name="catalog_edit"),
    path("catalogos/<slug:kind>/<int:pk>/estado/", views.catalog_set_active, name="catalog_set_active"),
]
