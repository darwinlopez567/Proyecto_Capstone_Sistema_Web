from django.urls import path

from apps.history import views as history_views
from apps.monitoring import views

app_name = "monitoring"

urlpatterns = [
    path("", views.board, name="index"),
    path("<int:plant_id>/<int:category_id>/", views.delivery_detail, name="detail"),
    path("cierre/", views.closing_settings, name="settings"),
    path("calendario/", views.schedule_list, name="schedules"),
    path("calendario/<int:category_id>/", views.schedule_edit, name="schedule_edit"),
    path("reaperturas/", history_views.reopening_list, name="reopenings"),
    path("reaperturas/solicitudes/", history_views.reopening_inbox, name="reopening_inbox"),
    path("reaperturas/nueva/", history_views.reopening_create, name="reopening_create"),
    path("reaperturas/<int:request_id>/cancelar/", history_views.reopening_cancel, name="reopening_cancel"),
    path("reaperturas/<int:request_id>/aprobar/", history_views.reopening_approve, name="reopening_approve"),
    path("reaperturas/<int:request_id>/rechazar/", history_views.reopening_reject, name="reopening_reject"),
]
