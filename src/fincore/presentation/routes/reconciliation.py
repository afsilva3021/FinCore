"""Rotas: Importação OFX e conciliação bancária."""

from uuid import UUID

from django.db import IntegrityError
from django.http import HttpRequest, HttpResponse
from django.urls import path
from django.views.decorators.http import require_GET, require_POST

from fincore.application.queries import (
    active_accounts,
    matches_by_statement,
    reconciliation_candidates,
    statement_query,
)
from fincore.application.reconciliation import (
    import_ofx,
    match_statement_transaction,
    unmatch_statement_transaction,
)
from fincore.infrastructure.models import Organization
from fincore.presentation.props import account_option, clean_form, iso, money
from fincore.presentation.web import (
    CurrentUser,
    _form_data,
    _inertia,
    _paginate,
    _redirect,
    _valid_csrf,
    login_required,
)


def _render_reconciliation(
    request: HttpRequest,
    current: CurrentUser,
    organization: Organization,
    message: str | None = None,
    error: str | None = None,
    form: dict[str, str] | None = None,
    *,
    status: int = 200,
) -> HttpResponse:
    imported, pagination = _paginate(statement_query(organization), request)
    # Vínculos e candidatos da página em duas queries (antes: duas por linha do extrato).
    matches = matches_by_statement(item.id for item in imported)
    candidates = reconciliation_candidates(organization, imported)
    rows = [
        {
            "id": str(item.id),
            "posted_at": iso(item.posted_at),
            "account_name": item.account.name,
            "description": item.description,
            "external_id": item.external_id,
            "amount": money(item.amount),
            "is_matched": item.id in matches,
            "candidates": [
                {
                    "id": str(movement.id),
                    "description": movement.description,
                    "amount": money(movement.amount),
                }
                for movement in candidates.get((item.account_id, item.posted_at), [])
            ],
        }
        for item in imported
    ]
    return _inertia(
        request,
        "Reconciliation",
        {
            "accounts": [account_option(account) for account in active_accounts(organization)],
            "rows": rows,
            "pagination": pagination.as_props(),
            "message": message,
            "form": clean_form(form),
            "errors": {"form": error} if error else {},
        },
        current=current,
        organization=organization,
        status=status,
        page_url="/reconciliation",
    )


@require_GET
@login_required
def reconciliation_page(request: HttpRequest, current: CurrentUser) -> HttpResponse:
    return _render_reconciliation(request, current, current[1].organization)


@require_POST
@login_required
def import_statement_page(request: HttpRequest, current: CurrentUser) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/reconciliation")
    try:
        created, duplicates = import_ofx(
            organization, UUID(form.get("account_id", "")), form.get("ofx_content", "")
        )
    except (ValueError, KeyError) as exc:
        return _render_reconciliation(
            request, current, organization, error=str(exc), form=form, status=400
        )
    return _render_reconciliation(
        request,
        current,
        organization,
        message=f"{created} lançamento(s) importado(s); {duplicates} duplicado(s) ignorado(s).",
    )


@require_POST
@login_required
def match_statement_page(
    request: HttpRequest, current: CurrentUser, statement_id: str
) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/reconciliation")
    try:
        match_statement_transaction(
            organization,
            current[0],
            UUID(statement_id),
            UUID(form.get("financial_transaction_id", "")),
        )
    except (ValueError, KeyError, IntegrityError) as exc:
        return _render_reconciliation(
            request,
            current,
            organization,
            error=str(exc) or "Vínculo já utilizado.",
            status=400,
        )
    return _redirect("/reconciliation")


@require_POST
@login_required
def unmatch_statement_page(
    request: HttpRequest, current: CurrentUser, statement_id: str
) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/reconciliation")
    try:
        unmatch_statement_transaction(organization, current[0], UUID(statement_id))
    except (ValueError, KeyError) as exc:
        return _render_reconciliation(request, current, organization, error=str(exc), status=400)
    return _redirect("/reconciliation")


urlpatterns = [
    path("reconciliation", reconciliation_page),
    path("reconciliation/import", import_statement_page),
    path("reconciliation/<str:statement_id>/match", match_statement_page),
    path("reconciliation/<str:statement_id>/unmatch", unmatch_statement_page),
]
