# Restringen una vista por rol o por permiso de módulo; la verificación ocurre
# en el servidor en cada petición.

from functools import wraps

from django.core.exceptions import PermissionDenied

from core.module_permissions import Action


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if request.user.role not in roles:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


def module_permission_required(module: str, action: str = Action.VIEW):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.has_module_permission(module, action):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
