from django.apps import AppConfig
from django.db.models.signals import post_migrate


class UsersConfig(AppConfig):
    name = "apps.users"
    label = "users"
    verbose_name = "Usuarios y permisos"

    def ready(self):
        from .signals import create_initial_admin

        post_migrate.connect(create_initial_admin, sender=self)
