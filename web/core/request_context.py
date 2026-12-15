# Guarda la IP y el usuario de la petición en curso para que la bitácora los
# registre sin que cada servicio tenga que pasarlos.

from contextvars import ContextVar
from dataclasses import dataclass


@dataclass(frozen=True)
class RequestInfo:
    ip_address: str | None
    user_id: int | None
    user_email: str | None


_current: ContextVar[RequestInfo | None] = ContextVar("current_request", default=None)


def current_request() -> RequestInfo | None:
    return _current.get()


def client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
    return ip[:45] if ip else None


class RequestContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        logged = user is not None and user.is_authenticated
        info = RequestInfo(client_ip(request), user.pk if logged else None, user.email if logged else None)
        token = _current.set(info)
        try:
            return self.get_response(request)
        finally:
            _current.reset(token)
