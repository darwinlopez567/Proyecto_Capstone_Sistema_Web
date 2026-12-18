from django.conf import settings

from apps.users.services.factory import initial_admin_service


def create_initial_admin(sender, **kwargs):
    initial_admin_service().ensure(settings.INITIAL_ADMIN_EMAIL, settings.INITIAL_ADMIN_PASSWORD)
