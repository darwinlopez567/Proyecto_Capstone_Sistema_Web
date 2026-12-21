from django.urls import path

from apps.rules import views

app_name = "rules"

urlpatterns = [
    path("", views.rule_list, name="index"),
    path("<int:category_id>/", views.rule_detail, name="detail"),
    path("<int:category_id>/editar/", views.draft_open, name="draft_open"),
    path("<int:category_id>/borrador/", views.draft_detail, name="draft"),
    path("<int:category_id>/borrador/publicar/", views.draft_publish, name="draft_publish"),
    path("<int:category_id>/borrador/descartar/", views.draft_discard, name="draft_discard"),
    path("<int:category_id>/borrador/nueva/", views.rule_create, name="rule_create"),
    path("regla/<int:pk>/editar/", views.rule_edit, name="rule_edit"),
    path("regla/<int:pk>/estado/", views.rule_toggle, name="rule_toggle"),
    path("regla/<int:pk>/quitar/", views.rule_delete, name="rule_delete"),
    path("<int:category_id>/versiones/<int:number>/", views.version_detail, name="version"),
    path(
        "<int:category_id>/versiones/<int:number>/activar/", views.version_activate, name="version_activate"
    ),
    path("<int:category_id>/versiones/<int:number>/copiar/", views.version_copy, name="version_copy"),
]
