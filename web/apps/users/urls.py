from django.urls import path

from apps.users import views

app_name = "users"

urlpatterns = [
    path("", views.user_list, name="index"),
    path("nuevo/", views.create_account, name="create"),
    path("nuevo/alcance/", views.create_scope, name="create_scope"),
]
