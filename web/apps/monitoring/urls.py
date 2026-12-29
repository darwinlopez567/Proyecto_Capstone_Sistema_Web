from django.urls import path

from apps.monitoring import views

app_name = "monitoring"

urlpatterns = [
    path("", views.board, name="index"),
    path("<int:plant_id>/<int:category_id>/", views.delivery_detail, name="detail"),
    path("calendario/", views.schedule_list, name="schedules"),
    path("calendario/<int:category_id>/", views.schedule_edit, name="schedule_edit"),
]
