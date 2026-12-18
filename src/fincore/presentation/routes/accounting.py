"""Rotas: Plano de contas e diário contábil."""

from datetime import date
from uuid import UUID

from django.db import IntegrityError
from django.http import HttpRequest, HttpResponse
from django.urls import path
from django.views.decorators.http import require_GET, require_POST

from fincore.application.accounting import (
    create_journal_entry,
    create_ledger_account,
    post_journal_entry,
    reverse_journal_entry,
    update_draft_journal_entry,
)
from fincore.presentation.web import (
    CurrentUser,
    _form_data,
    _journal_lines_from_form,
    _redirect,
    _render_accounting,
    _valid_csrf,
    login_required,
)


@require_GET
@login_required
def accounting_page(request: HttpRequest, current: CurrentUser) -> HttpResponse:
    return _render_accounting(request, current, current[1].organization)


@require_POST
@login_required
def create_ledger_account_page(request: HttpRequest, current: CurrentUser) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/accounting")
    try:
        create_ledger_account(
            organization,
            current[0],
            form.get("code", "").strip(),
            form.get("name", "").strip(),
            form.get("account_type", ""),
            UUID(form["parent_id"]) if form.get("parent_id") else None,
            form.get("account_kind", "analytic") == "synthetic",
        )
    except (ValueError, KeyError) as exc:
        return _render_accounting(
            request,
            current,
            organization,
            str(exc) or "Selecione uma conta superior válida.",
            open_drawer="account",
            status=400,
        )
    except IntegrityError:
        return _render_accounting(
            request,
            current,
            organization,
            "Este código contábil já está em uso.",
            open_drawer="account",
            status=409,
        )
    return _redirect("/accounting")


@require_POST
@login_required
def create_journal_page(request: HttpRequest, current: CurrentUser) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/accounting")
    try:
        entry = create_journal_entry(
            organization=organization,
            user=current[0],
            idempotency_key=UUID(form.get("idempotency_key", "")),
            entry_date=date.fromisoformat(form.get("entry_date", "")),
            description=form.get("description", "").strip(),
            lines=_journal_lines_from_form(form),
        )
        if form.get("action") == "post":
            post_journal_entry(organization, entry.id)
    except (ValueError, KeyError) as exc:
        return _render_accounting(
            request, current, organization, str(exc), open_drawer="entry", status=400
        )
    except IntegrityError:
        return _render_accounting(
            request,
            current,
            organization,
            "Não foi possível salvar o lançamento.",
            open_drawer="entry",
            status=409,
        )
    return _redirect("/accounting")


@require_POST
@login_required
def update_draft_page(request: HttpRequest, current: CurrentUser, entry_id: str) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/accounting")
    try:
        entry = update_draft_journal_entry(
            organization=organization,
            entry_id=UUID(entry_id),
            entry_date=date.fromisoformat(form.get("entry_date", "")),
            description=form.get("description", ""),
            lines=_journal_lines_from_form(form),
        )
        if form.get("action") == "post":
            post_journal_entry(organization, entry.id)
    except (ValueError, KeyError) as exc:
        return _render_accounting(request, current, organization, str(exc), status=400)
    return _redirect("/accounting")


@require_POST
@login_required
def post_journal_page(request: HttpRequest, current: CurrentUser, entry_id: str) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/accounting")
    try:
        post_journal_entry(organization, UUID(entry_id))
    except (ValueError, KeyError) as exc:
        return _render_accounting(request, current, organization, str(exc), status=400)
    return _redirect("/accounting")


@require_POST
@login_required
def reverse_journal_page(request: HttpRequest, current: CurrentUser, entry_id: str) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/accounting")
    try:
        reverse_journal_entry(organization, current[0], UUID(entry_id))
    except (ValueError, KeyError) as exc:
        return _render_accounting(request, current, organization, str(exc), status=400)
    return _redirect("/accounting")


urlpatterns = [
    path("accounting", accounting_page),
    path("accounting/accounts", create_ledger_account_page),
    path("accounting/journals", create_journal_page),
    path("accounting/journals/<str:entry_id>/update", update_draft_page),
    path("accounting/journals/<str:entry_id>/post", post_journal_page),
    path("accounting/journals/<str:entry_id>/reverse", reverse_journal_page),
]
