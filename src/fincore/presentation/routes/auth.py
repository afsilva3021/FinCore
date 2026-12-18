"""Rotas: Login, cadastro, logout e visão geral."""

import secrets
from decimal import Decimal

from django.db import IntegrityError
from django.http import HttpRequest, HttpResponse
from django.urls import path
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from itsdangerous import BadSignature, SignatureExpired

from fincore.application.finance import get_account_balances
from fincore.application.identity import (
    PASSWORD_RULES_TEXT,
    login_with_throttle,
    register_user,
    revoke_sessions,
)
from fincore.application.queries import (
    first_active_membership,
    open_transaction_count,
    recent_transactions,
)
from fincore.application.reports import realized_totals
from fincore.config.settings import settings
from fincore.presentation.props import account_row, money, movement_row
from fincore.presentation.web import (
    COOKIE_AUTH,
    COOKIE_CSRF,
    CSRF_TTL_SECONDS,
    SESSION_TTL_SECONDS,
    CurrentUser,
    _client_ip,
    _cookie_value,
    _csrf_cookie,
    _current_user,
    _form_data,
    _inertia,
    _redirect,
    _session_token,
    _set_cookie,
    _valid_csrf,
    csrf_serializer,
    login_required,
)


def login_view(
    request: HttpRequest, csrf: str, error: str | None = None, status: int = 200
) -> HttpResponse:
    return _inertia(
        request,
        "Auth/Login",
        {
            "csrf": csrf,
            "registration_open": settings.allow_registration,
            "errors": {"form": error} if error else {},
        },
        status=status,
        page_url="/login",
    )


def register_view(
    request: HttpRequest,
    csrf: str,
    error: str | None = None,
    status: int = 200,
    form: dict[str, str] | None = None,
) -> HttpResponse:
    return _inertia(
        request,
        "Auth/Register",
        {
            "csrf": csrf,
            "form": form or {},
            "password_rules": PASSWORD_RULES_TEXT,
            "errors": {"form": error} if error else {},
        },
        status=status,
        page_url="/register",
    )


@require_GET
def home(request: HttpRequest) -> HttpResponse:
    if _current_user(request):
        return _redirect("/dashboard", 302)
    return _redirect("/login", 302)


@require_http_methods(["GET", "POST"])
def login_endpoint(request: HttpRequest) -> HttpResponse:
    if request.method == "GET":
        csrf = secrets.token_urlsafe(24)
        response = login_view(request, csrf)
        _set_cookie(response, COOKIE_CSRF, csrf_serializer.dumps(csrf), CSRF_TTL_SECONDS)
        return response

    form = _form_data(request)
    csrf_cookie = _cookie_value(request, COOKIE_CSRF)
    try:
        expected_csrf = csrf_serializer.loads(csrf_cookie or "", max_age=CSRF_TTL_SECONDS)
    except BadSignature, SignatureExpired:
        expected_csrf = None
    if expected_csrf is None or expected_csrf != form.get("csrf"):
        return login_view(request, "", "Atualize a página e tente novamente.", 400)
    result = login_with_throttle(
        form.get("email", ""), form.get("password", ""), _client_ip(request)
    )
    if result.session is None:
        if result.locked_minutes:
            message = (
                f"Muitas tentativas de login. Tente novamente em {result.locked_minutes} minuto(s)."
            )
            status = 429
        else:
            message, status = "E-mail ou senha inválidos.", 401
        response = login_view(request, expected_csrf, message, status)
        if csrf_cookie is not None:
            _set_cookie(response, COOKIE_CSRF, csrf_cookie, CSRF_TTL_SECONDS)
        return response
    user, membership = result.session
    token = _session_token(user, membership)
    response = _redirect("/dashboard")
    _set_cookie(response, COOKIE_AUTH, token, SESSION_TTL_SECONDS)
    _csrf_cookie(response, secrets.token_urlsafe(24))
    return response


@require_http_methods(["GET", "POST"])
def register_endpoint(request: HttpRequest) -> HttpResponse:
    if request.method == "GET":
        if not settings.allow_registration:
            return _redirect("/login")
        csrf = secrets.token_urlsafe(24)
        response = register_view(request, csrf)
        _set_cookie(response, COOKIE_CSRF, csrf_serializer.dumps(csrf), CSRF_TTL_SECONDS)
        return response

    if not settings.allow_registration:
        return HttpResponse(
            "Cadastro público desativado.",
            status=403,
            content_type="text/plain; charset=utf-8",
        )
    form = _form_data(request)
    csrf_cookie = _cookie_value(request, COOKIE_CSRF)
    try:
        expected_csrf = csrf_serializer.loads(csrf_cookie or "", max_age=CSRF_TTL_SECONDS)
    except BadSignature, SignatureExpired:
        expected_csrf = None
    if expected_csrf is None or expected_csrf != form.get("csrf"):
        return register_view(request, "", "Atualize a página e tente novamente.", 400)
    full_name = form.get("full_name", "").strip()
    email = form.get("email", "").strip().lower()
    organization = form.get("organization", "").strip()
    password = form.get("password", "")
    password_confirm = form.get("password_confirm", "")
    # Os campos preenchidos voltam ao formulário em caso de erro; as senhas, nunca.
    filled = {"full_name": full_name, "email": email, "organization": organization}

    def register_error(message: str, status: int) -> HttpResponse:
        response = register_view(request, expected_csrf, message, status, filled)
        if csrf_cookie is not None:
            _set_cookie(response, COOKIE_CSRF, csrf_cookie, CSRF_TTL_SECONDS)
        return response

    if not all((full_name, email, organization)):
        return register_error("Preencha nome, organização e e-mail.", 400)
    if not secrets.compare_digest(password.encode(), password_confirm.encode()):
        return register_error("A confirmação de senha não confere com a senha.", 400)
    try:
        user = register_user(full_name, email, password, organization)
    except ValueError as exc:
        return register_error(str(exc), 400)
    except IntegrityError:
        return register_error("Este e-mail já está cadastrado.", 409)
    membership = first_active_membership(user)
    assert membership is not None
    response = _redirect("/dashboard")
    session = _session_token(user, membership)
    _set_cookie(response, COOKIE_AUTH, session, SESSION_TTL_SECONDS)
    _csrf_cookie(response, secrets.token_urlsafe(24))
    return response


@require_POST
def logout_endpoint(request: HttpRequest) -> HttpResponse:
    form = _form_data(request)
    if not _valid_csrf(request, form.get("csrf", "")):
        return _redirect("/login")
    current = _current_user(request)
    if current is not None:
        revoke_sessions(current[0])
    response = _redirect("/login")
    _set_cookie(response, COOKIE_AUTH, "", 0)
    return response


@require_GET
@login_required
def dashboard(request: HttpRequest, current: CurrentUser) -> HttpResponse:
    _, membership = current
    organization = membership.organization
    balances = get_account_balances(organization)
    income, expenses = realized_totals(organization)
    open_count = open_transaction_count(organization)
    total = sum((balance for _, balance in balances), Decimal("0.00"))
    return _inertia(
        request,
        "Dashboard",
        {
            "total_balance": money(total),
            "income": money(income),
            "expenses": money(expenses),
            "open_count": open_count,
            "balances": [account_row(account, balance) for account, balance in balances],
            "recent": [movement_row(item) for item in recent_transactions(organization, 5)],
        },
        current=current,
        organization=organization,
    )


urlpatterns = [
    path("", home),
    path("login", login_endpoint),
    path("register", register_endpoint),
    path("logout", logout_endpoint),
    path("dashboard", dashboard),
]
