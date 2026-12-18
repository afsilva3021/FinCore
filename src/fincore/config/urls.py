"""Configuração principal de URLs do Django para o FinCore."""

import json

from django.http import HttpRequest, HttpResponse
from django.urls import path
from django.views.decorators.http import require_GET

from fincore.presentation.health import database_is_ready
from fincore.presentation.routes import urlpatterns as route_urls


@require_GET
def health(request: HttpRequest) -> HttpResponse:
    if database_is_ready():
        body = {"status": "ok", "database": "connected"}
        status_code = 200
    else:
        body = {"status": "unavailable", "database": "disconnected"}
        status_code = 503
    return HttpResponse(
        json.dumps(body),
        status=status_code,
        content_type="application/json; charset=utf-8",
    )


urlpatterns = [
    path("health", health),
    *route_urls,
]
