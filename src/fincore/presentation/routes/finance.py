"""Rotas: Contas, categorias, transações e títulos a pagar/receber."""

from datetime import date
from uuid import UUID

from django.db import IntegrityError
from django.http import HttpRequest, HttpResponse
from django.urls import path
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from fincore.application.finance import (
    create_account,
    create_category,
    create_movement,
    create_transfer,
    parse_money,
    parse_opening_balance,
    reverse_movement,
    set_account_active,
    settle_movement,
    update_account,
)
from fincore.application.queries import get_account
from fincore.application.titles import (
    cancel_title,
    create_titles,
    parse_adjustment,
    settle_title,
)
from fincore.presentation.web import (
    CurrentUser,
    _current_user,
    _form_data,
    _form_date,
    _form_uuid,
    _redirect,
    _render_accounts,
    _render_categories,
    _render_title_register,
    _render_transactions,
    _title_from_path,
    _valid_csrf,
    login_required,
)


@require_http_methods(["GET", "POST"])
@login_required
def accounts_endpoint(request: HttpRequest, current: CurrentUser) -> HttpResponse:
    organization = current[1].organization
    if request.method == "GET":
        return _render_accounts(request, current, organization)
    form = _form_data(request)
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/accounts")
    try:
        opening_balance = parse_opening_balance(form.get("opening_balance", ""))
        account_type = form.get("account_type", "")
        bank_code = form.get("bank_code", "").strip()
        branch_number = form.get("branch_number", "").strip()
        account_number = form.get("account_number", "").strip()
        if account_type == "bank" and not all((bank_code, branch_number, account_number)):
            raise ValueError("Informe código do banco, agência com dígito e número da conta.")
        create_account(
            organization,
            current[0],
            form.get("name", "").strip(),
            account_type,
            opening_balance,
            form.get("bank_name", ""),
            bank_code,
            branch_number,
            account_number,
        )
    except ValueError as exc:
        return _render_accounts(request, current, organization, str(exc), status=400)
    except IntegrityError:
        return _render_accounts(
            request, current, organization, "Já existe uma conta com esse nome.", status=409
        )
    return _redirect("/accounts")


@require_GET
@login_required
def edit_account_page(request: HttpRequest, current: CurrentUser, account_id: str) -> HttpResponse:
    try:
        parsed_id = UUID(account_id)
    except ValueError:
        return _redirect("/accounts")
    organization = current[1].organization
    account = get_account(organization, parsed_id)
    if account is None:
        return _redirect("/accounts")
    return _render_accounts(request, current, organization, editing_account=account)


@require_POST
@login_required
def update_account_page(
    request: HttpRequest, current: CurrentUser, account_id: str
) -> HttpResponse:
    try:
        parsed_id = UUID(account_id)
    except ValueError:
        return _redirect("/accounts")
    form = _form_data(request)
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/accounts")
    organization = current[1].organization
    account = get_account(organization, parsed_id)
    if account is None:
        return _redirect("/accounts")
    try:
        update_account(
            organization,
            parsed_id,
            form.get("name", "").strip(),
            form.get("account_type", ""),
            form.get("bank_name", ""),
            form.get("bank_code", ""),
            form.get("branch_number", ""),
            form.get("account_number", ""),
        )
    except ValueError as exc:
        return _render_accounts(request, current, organization, str(exc), account, form, status=400)
    except IntegrityError:
        return _render_accounts(
            request,
            current,
            organization,
            "Já existe uma conta com esse nome.",
            account,
            form,
            status=409,
        )
    return _redirect("/accounts")


@require_POST
@login_required
def set_account_active_page(
    request: HttpRequest, current: CurrentUser, account_id: str
) -> HttpResponse:
    try:
        parsed_id = UUID(account_id)
    except ValueError:
        return _redirect("/accounts")
    form = _form_data(request)
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/accounts")
    if form.get("is_active") not in {"true", "false"}:
        return _redirect("/accounts")
    try:
        set_account_active(
            current[1].organization,
            parsed_id,
            form["is_active"] == "true",
        )
    except ValueError:
        pass
    return _redirect("/accounts")


@require_http_methods(["GET", "POST"])
@login_required
def categories_endpoint(request: HttpRequest, current: CurrentUser) -> HttpResponse:
    organization = current[1].organization
    if request.method == "GET":
        return _render_categories(request, current, organization)
    form = _form_data(request)
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/categories")
    try:
        create_category(
            organization,
            current[0],
            form.get("name", "").strip(),
            form.get("transaction_type", ""),
            form.get("category_kind", "analytic"),
            UUID(form["parent_id"]) if form.get("parent_id") else None,
        )
    except (ValueError, KeyError) as exc:
        return _render_categories(
            request,
            current,
            organization,
            str(exc) or "Selecione uma categoria superior válida.",
            form,
            status=400,
        )
    except IntegrityError:
        return _render_categories(
            request,
            current,
            organization,
            "Essa categoria já existe para esse tipo.",
            form,
            status=409,
        )
    return _redirect("/categories")


@require_http_methods(["GET", "POST"])
@login_required
def transactions_endpoint(request: HttpRequest, current: CurrentUser) -> HttpResponse:
    organization = current[1].organization
    if request.method == "GET":
        default_type = request.GET.get("type", "income")
        if default_type not in {"income", "expense", "transfer"}:
            default_type = "income"
        return _render_transactions(request, current, organization, default_type=default_type)

    form = _form_data(request)
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/transactions")
    try:
        operation_key = UUID(form.get("operation_key", ""))
        account_id = UUID(form.get("account_id", ""))
        competence_date = date.fromisoformat(form.get("competence_date", ""))
        amount = parse_money(form.get("amount", ""))
        transaction_type = form.get("transaction_type", "")
        if transaction_type == "transfer":
            create_transfer(
                organization=organization,
                user=current[0],
                operation_key=operation_key,
                source_id=account_id,
                target_id=UUID(form.get("target_account_id", "")),
                amount=amount,
                description=form.get("description", "").strip(),
                competence_date=competence_date,
            )
        else:
            category_id = UUID(form["category_id"]) if form.get("category_id") else None
            due_date = date.fromisoformat(form["due_date"]) if form.get("due_date") else None
            create_movement(
                organization=organization,
                user=current[0],
                operation_key=operation_key,
                account_id=account_id,
                category_id=category_id,
                transaction_type=transaction_type,
                description=form.get("description", "").strip(),
                amount=amount,
                competence_date=competence_date,
                due_date=due_date,
                settled=form.get("status") == "settled",
            )
    except (ValueError, KeyError) as exc:
        return _render_transactions(request, current, organization, str(exc), form, status=400)
    except IntegrityError:
        return _render_transactions(
            request,
            current,
            organization,
            "Não foi possível salvar; confira se a movimentação já foi enviada.",
            form,
            status=409,
        )
    return _redirect("/transactions")


def _submit_title_form(request: HttpRequest, title_type: str) -> HttpResponse:
    current = _current_user(request)
    if current is None:
        return _redirect("/login")
    form = _form_data(request)
    organization = current[1].organization
    target = "/payables" if title_type == "payable" else "/receivables"
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect(target)
    try:
        installment_count = int(form.get("installment_count", "1"))
        category_id = UUID(form["category_id"]) if form.get("category_id") else None
        create_titles(
            organization=organization,
            user=current[0],
            title_type=title_type,
            description=form.get("description", ""),
            counterparty_name=form.get("counterparty_name", ""),
            party_type=form.get(
                "party_type", "supplier" if title_type == "payable" else "customer"
            ),
            account_id=UUID(form.get("account_id", "")),
            category_id=category_id,
            amount=parse_money(form.get("amount", "")),
            issue_date=date.fromisoformat(form.get("issue_date", "")),
            due_date=date.fromisoformat(form.get("due_date", "")),
            payment_method=form.get("payment_method", "other"),
            payment_terms=form.get("payment_terms", "cash"),
            installment_count=installment_count,
            document_number=form.get("document_number", ""),
            document_type=form.get("document_type", ""),
            document_series=form.get("document_series", ""),
            cost_center=form.get("cost_center", ""),
            project=form.get("project", ""),
            expected_receipt_date=(
                date.fromisoformat(form["expected_receipt_date"])
                if form.get("expected_receipt_date")
                else None
            ),
            collection_sent_date=(
                date.fromisoformat(form["collection_sent_date"])
                if form.get("collection_sent_date")
                else None
            ),
            barcode=form.get("barcode", ""),
            beneficiary=form.get("beneficiary", ""),
            approver_reference=form.get("approver_reference", ""),
            payment_details=form.get("payment_details", ""),
            related_reference=form.get("related_reference", ""),
            charge_reference=form.get("charge_reference", ""),
            attachment_reference=form.get("attachment_reference", ""),
            notes=form.get("notes", ""),
        )
    except (ValueError, KeyError) as exc:
        return _render_title_register(
            request,
            current,
            organization,
            title_type,
            str(exc) or "Confira os dados do título.",
            form,
            status=400,
        )
    except IntegrityError:
        return _render_title_register(
            request,
            current,
            organization,
            title_type,
            "Não foi possível salvar o título; confira os dados e tente novamente.",
            form,
            status=409,
        )
    return _redirect(target)


@require_http_methods(["GET", "POST"])
def payables_endpoint(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        return _submit_title_form(request, "payable")
    current = _current_user(request)
    if current is None:
        return _redirect("/login")
    return _render_title_register(request, current, current[1].organization, "payable")


@require_http_methods(["GET", "POST"])
def receivables_endpoint(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        return _submit_title_form(request, "receivable")
    current = _current_user(request)
    if current is None:
        return _redirect("/login")
    return _render_title_register(request, current, current[1].organization, "receivable")


@require_POST
@login_required
def title_settlement_page(
    request: HttpRequest, current: CurrentUser, title_id: str
) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    title = _title_from_path(title_id, organization)
    title_type = title.title_type if title else "payable"
    target = "/payables" if title_type == "payable" else "/receivables"
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect(target)
    try:
        if title is None:
            raise ValueError("Título não encontrado nesta organização.")
        settle_title(
            organization=organization,
            user=current[0],
            title_id=title.id,
            operation_key=_form_uuid(
                form, "operation_key", "Atualize a página e tente a baixa novamente."
            ),
            amount_applied=parse_money(form.get("amount_applied", "")),
            paid_on=_form_date(form, "paid_on", "Informe uma data de pagamento válida."),
            account_id=_form_uuid(
                form, "account_id", "Selecione uma conta financeira válida para a baixa."
            ),
            payment_method=form.get("payment_method", "other"),
            discount=parse_adjustment(form.get("discount", "0")),
            interest=parse_adjustment(form.get("interest", "0")),
            fine=parse_adjustment(form.get("fine", "0")),
            fees=parse_adjustment(form.get("fees", "0")),
            proof_reference=form.get("proof_reference", ""),
            notes=form.get("notes", ""),
        )
        return _redirect(target)
    except ValueError as exc:
        return _render_title_register(
            request, current, organization, title_type, str(exc), status=400
        )


@require_POST
@login_required
def cancel_title_page(request: HttpRequest, current: CurrentUser, title_id: str) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    title = _title_from_path(title_id, organization)
    title_type = title.title_type if title else "payable"
    target = "/payables" if title_type == "payable" else "/receivables"
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect(target)
    try:
        if title is None:
            raise ValueError("Título não encontrado nesta organização.")
        cancel_title(organization=organization, title_id=title.id)
        return _redirect(target)
    except ValueError as exc:
        return _render_title_register(
            request, current, organization, title_type, str(exc), status=400
        )


@require_POST
@login_required
def settle_transaction_page(
    request: HttpRequest, current: CurrentUser, transaction_id: str
) -> HttpResponse:
    form = _form_data(request)
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/transactions")
    try:
        movement_id = UUID(transaction_id)
    except ValueError:
        return _redirect("/transactions")
    settle_movement(current[1].organization, current[0], movement_id)
    return_to = form.get("return_to", "")
    if return_to not in {"/payables", "/receivables"}:
        return_to = "/transactions"
    return _redirect(return_to)


@require_POST
@login_required
def reverse_transaction_page(
    request: HttpRequest, current: CurrentUser, transaction_id: str
) -> HttpResponse:
    form = _form_data(request)
    organization = current[1].organization
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/transactions")
    try:
        reverse_movement(
            organization,
            current[0],
            UUID(transaction_id),
            UUID(form.get("operation_key", "")),
            date.today(),
        )
    except (ValueError, KeyError, IntegrityError) as exc:
        return _render_transactions(
            request,
            current,
            organization,
            str(exc) or "Não foi possível estornar esta movimentação.",
            status=400,
        )
    return _redirect("/transactions")


urlpatterns = [
    path("accounts", accounts_endpoint),
    path("accounts/<str:account_id>/edit", edit_account_page),
    path("accounts/<str:account_id>/update", update_account_page),
    path("accounts/<str:account_id>/active", set_account_active_page),
    path("categories", categories_endpoint),
    path("transactions", transactions_endpoint),
    path("transactions/<str:transaction_id>/settle", settle_transaction_page),
    path("transactions/<str:transaction_id>/reverse", reverse_transaction_page),
    path("payables", payables_endpoint),
    path("receivables", receivables_endpoint),
    path("titles/<str:title_id>/settlements", title_settlement_page),
    path("titles/<str:title_id>/cancel", cancel_title_page),
]
