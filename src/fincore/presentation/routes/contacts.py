"""Rotas: Clientes e fornecedores."""

import json
from urllib.parse import urlencode
from uuid import UUID

from django.http import HttpRequest, HttpResponse
from django.urls import path
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from fincore.application.counterparties import (
    get_counterparty,
    save_counterparty,
    set_counterparty_active,
)
from fincore.infrastructure.cep_lookup import CepLookupError, lookup_cep
from fincore.infrastructure.models import Organization
from fincore.presentation.web import (
    CurrentUser,
    _current_user,
    _form_data,
    _redirect,
    _render_counterparties,
    _response,
    _valid_csrf,
    login_required,
)


def _render(
    request: HttpRequest,
    current: CurrentUser,
    organization: Organization,
    *,
    role: str = "all",
    status: str = "all",
    form: dict[str, str] | None = None,
    error: str | None = None,
    message: str | None = None,
    editing: bool = False,
) -> HttpResponse:
    return _render_counterparties(
        request,
        current,
        organization,
        role=role,
        status=status,
        form=form,
        error=error,
        message=message,
        editing=editing,
    )


def _index(request: HttpRequest, role_override: str | None = None) -> HttpResponse:
    current = _current_user(request)
    if current is None:
        return _redirect("/login")
    role = role_override or request.GET.get("role", "all")
    status = request.GET.get("status", "all")
    message = request.GET.get("message", "")
    return _render(
        request,
        current,
        current[1].organization,
        role=role,
        status=status,
        message=message,
    )


def _save_page(request: HttpRequest, contact_id: UUID | None = None) -> HttpResponse:
    current = _current_user(request)
    if current is None:
        return _redirect("/login")
    form = _form_data(request)
    organization = current[1].organization
    role = form.get("role", "all")
    status = form.get("status", "all")
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/contacts")
    try:
        save_counterparty(
            organization=organization,
            counterparty_id=contact_id,
            person_type=form.get("person_type", ""),
            name=form.get("name", ""),
            trade_name=form.get("trade_name", ""),
            tax_id=form.get("tax_id", ""),
            is_customer=form.get("is_customer", "").lower() in {"true", "on", "1"},
            is_supplier=form.get("is_supplier", "").lower() in {"true", "on", "1"},
            email=form.get("email", ""),
            phone=form.get("phone", ""),
            postal_code=form.get("postal_code", ""),
            street=form.get("street", ""),
            address_number=form.get("address_number", ""),
            complement=form.get("complement", ""),
            district=form.get("district", ""),
            city=form.get("city", ""),
            state=form.get("state", ""),
            notes=form.get("notes", ""),
        )
    except ValueError as exc:
        form["id"] = str(contact_id) if contact_id else ""
        return _render(
            request,
            current,
            organization,
            role=role,
            status=status,
            form=form,
            error=str(exc),
            editing=contact_id is not None,
        )
    role = role if role in {"all", "customer", "supplier"} else "all"
    status = status if status in {"all", "active", "inactive"} else "all"
    message = "Contato atualizado." if contact_id else "Contato cadastrado."
    query = urlencode({"role": role, "status": status, "message": message})
    return _redirect(f"/contacts?{query}")


@require_http_methods(["GET", "POST"])
def contacts_endpoint(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        return _save_page(request)
    return _index(request)


@require_GET
def customers_page(request: HttpRequest) -> HttpResponse:
    return _index(request, "customer")


@require_GET
def suppliers_page(request: HttpRequest) -> HttpResponse:
    return _index(request, "supplier")


@require_GET
def postal_code_lookup(request: HttpRequest) -> HttpResponse:
    if _current_user(request) is None:
        return _redirect("/login")
    try:
        result = lookup_cep(request.GET.get("cep", ""))
        return HttpResponse(
            json.dumps(result, ensure_ascii=False),
            status=200,
            content_type="application/json; charset=utf-8",
        )
    except CepLookupError as exc:
        return HttpResponse(
            json.dumps({"message": str(exc)}, ensure_ascii=False),
            status=exc.status_code,
            content_type="application/json; charset=utf-8",
        )


@require_GET
@login_required
def edit_contact_page(request: HttpRequest, current: CurrentUser, contact_id: str) -> HttpResponse:
    try:
        contact = get_counterparty(current[1].organization, UUID(contact_id))
    except ValueError:
        contact = None
    if contact is None:
        return _response("Contato não encontrado.", 404)
    form = {
        "id": str(contact.id),
        "person_type": contact.person_type,
        "name": contact.name,
        "trade_name": contact.trade_name or "",
        "tax_id": contact.tax_id or "",
        "is_customer": "true" if contact.is_customer else "",
        "is_supplier": "true" if contact.is_supplier else "",
        "email": contact.email or "",
        "phone": contact.phone or "",
        "postal_code": contact.postal_code or "",
        "street": contact.street or "",
        "address_number": contact.address_number or "",
        "complement": contact.complement or "",
        "district": contact.district or "",
        "city": contact.city or "",
        "state": contact.state or "",
        "notes": contact.notes or "",
    }
    return _render(
        request,
        current,
        current[1].organization,
        role=request.GET.get("role", "all"),
        status=request.GET.get("status", "all"),
        form=form,
        editing=True,
    )


@require_POST
def update_contact_page(request: HttpRequest, contact_id: str) -> HttpResponse:
    try:
        parsed_id = UUID(contact_id)
    except ValueError:
        return _response("Contato não encontrado.", 404)
    return _save_page(request, parsed_id)


@require_POST
@login_required
def set_contact_active_page(
    request: HttpRequest, current: CurrentUser, contact_id: str
) -> HttpResponse:
    form = _form_data(request)
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/contacts")
    try:
        parsed_id = UUID(contact_id)
        is_active = form.get("is_active", "").lower() in {"true", "1", "on"}
        set_counterparty_active(current[1].organization, parsed_id, is_active)
    except ValueError as exc:
        role = form.get("role", "all")
        status = form.get("status", "all")
        return _render(
            request,
            current,
            current[1].organization,
            role=role,
            status=status,
            error=str(exc),
        )
    message = "Contato reativado." if is_active else "Contato inativado."
    role = form.get("role", "all")
    status = form.get("status", "all")
    role = role if role in {"all", "customer", "supplier"} else "all"
    status = status if status in {"all", "active", "inactive"} else "all"
    return _redirect(f"/contacts?{urlencode({'role': role, 'status': status, 'message': message})}")


urlpatterns = [
    path("contacts", contacts_endpoint),
    path("customers", customers_page),
    path("suppliers", suppliers_page),
    path("contacts/postal-code", postal_code_lookup),
    path("contacts/<str:contact_id>/edit", edit_contact_page),
    path("contacts/<str:contact_id>/update", update_contact_page),
    path("contacts/<str:contact_id>/active", set_contact_active_page),
]
