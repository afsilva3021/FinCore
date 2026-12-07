"""Rotas: Simuladores de integrações (sem chamadas externas)."""

from robyn import Request, Response

from fincore.application.finance import (
    parse_money,
)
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


def register_demo_integration_routes(app: object) -> None:
    async def render_demo(
        request: Request,
        current: CurrentUser,
        organization: Organization,
        result: SimulationResult | None = None,
        error: str | None = None,
        *,
        status: int = 200,
    ) -> Response:
        return await _inertia(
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

    @app.get("/integrations")
    @login_required
    async def integrations_page(request: Request, current: CurrentUser) -> Response:
        return await render_demo(request, current, await current[1].organization)

    @app.post("/integrations/simulate")
    @login_required
    async def simulate_integration_page(request: Request, current: CurrentUser) -> Response:
        form = _form_data(request)
        organization = await current[1].organization
        if not _valid_csrf(request, form.get("csrf", "")):
            return _redirect("/integrations")
        try:
            adapter = form.get("adapter", "")
            amount = parse_money(form["amount"]) if form.get("amount") else None
            result = simulate_adapter(adapter, amount)
        except (ValueError, KeyError) as exc:
            return await render_demo(request, current, organization, error=str(exc), status=400)
        return await render_demo(request, current, organization, result=result)
