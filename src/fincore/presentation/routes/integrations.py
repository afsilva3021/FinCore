"""Rotas: Simuladores de integrações (sem chamadas externas)."""

from django.http import HttpRequest, HttpResponse
from django.urls import path
from django.views.decorators.http import require_GET, require_POST

from fincore.application.finance import parse_money
from fincore.application.simulated_integrations import SimulationResult, simulate_adapter
from fincore.infrastructure.models import Organization
from fincore.presentation.props import money
from fincore.presentation.web import (
    CurrentUser,
    _form_data,
    _inertia,
    _redirect,
    _valid_csrf,
    login_required,
)


def _render_demo(
    request: HttpRequest,
    current: CurrentUser,
    organization: Organization,
    result: SimulationResult | None = None,
    error: str | None = None,
    *,
    status: int = 200,
) -> HttpResponse:
    return _inertia(
        request,
        "Integrations",
        {
            "result": (
                {
                    "adapter": result.adapter,
                    "status": result.status,
                    "message": result.message,
                    "reference": result.reference,
                    "amount": money(result.amount) if result.amount is not None else None,
                }
                if result
                else None
            ),
            "errors": {"form": error} if error else {},
        },
        current=current,
        organization=organization,
        status=status,
        page_url="/integrations",
    )


@require_GET
@login_required
def integrations_page(request: HttpRequest, current: CurrentUser) -> HttpResponse:
    return _render_demo(request, current, current[1].organization)


@require_POST
@login_required
def simulate_integration_page(request: HttpRequest, current: CurrentUser) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/integrations")
    try:
        adapter = form.get("adapter", "")
        amount = parse_money(form["amount"]) if form.get("amount") else None
        result = simulate_adapter(adapter, amount)
    except (ValueError, KeyError) as exc:
        return _render_demo(request, current, organization, error=str(exc), status=400)
    return _render_demo(request, current, organization, result=result)


urlpatterns = [
    path("integrations", integrations_page),
    path("integrations/simulate", simulate_integration_page),
]
