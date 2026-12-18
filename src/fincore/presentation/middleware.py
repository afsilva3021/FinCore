"""Middlewares HTTP do Django para cabeçalhos de segurança, Inertia e permissão de escrita."""

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

from fincore.config.settings import settings
from fincore.presentation.inertia import version_conflict
from fincore.presentation.security_headers import apply_security_headers
from fincore.presentation.web import enforce_write_permission


class SecurityHeadersMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        return apply_security_headers(response, https=settings.secure_cookies)


class InertiaVersionMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        conflict = version_conflict(request)
        if conflict is not None:
            return conflict
        return self.get_response(request)


class WritePermissionMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        blocked = enforce_write_permission(request)
        if blocked is not None:
            return blocked
        return self.get_response(request)
