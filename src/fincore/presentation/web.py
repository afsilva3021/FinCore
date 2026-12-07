"""Sessão, CSRF, autorização e montagem das páginas React servidas pelo Inertia."""

import json
import secrets
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from http.cookies import SimpleCookie
from urllib.parse import parse_qs, urlencode
from uuid import UUID, uuid4

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from robyn import Request, Response

from fincore.application.accounting import (
    get_ledger_balances,
    parse_line_amount,
)
from fincore.application.counterparties import (
    list_counterparties,
)
from fincore.application.finance import (
    get_account_balances,
)
from fincore.application.identity import (
    PASSWORD_RULES_TEXT,
)
from fincore.application.members import (
    ROLE_DESCRIPTIONS,
    ROLE_LABELS,
    can_manage_members,
    can_write,
    list_members,
    role_label,
)
from fincore.application.queries import (
    active_accounts,
    active_categories,
    analytic_categories,
    get_title,
    journal_entries_query,
    journal_lines_by_entry,
    reversed_entry_ids,
    session_membership,
    synthetic_root_categories,
    title_ids_with_settlements,
    titles_query,
    transactions_query,
    unsettled_titles,
)
from fincore.application.titles import (
    title_balances,
)
from fincore.config.settings import settings
from fincore.infrastructure.models import (
    FinancialAccount,
    FinancialTitle,
    Membership,
    Organization,
    User,
)
from fincore.presentation import inertia
from fincore.presentation.props import (
    account_option,
    account_row,
    category_option,
    clean_form,
    format_tax_id,
    iso,
    ledger_row,
    money,
    movement_row,
    title_row,
    uuid_text,
)

COOKIE_AUTH = "fincore_session"
COOKIE_CSRF = "fincore_csrf"
SESSION_TTL_SECONDS = 60 * 60 * 12
# O token CSRF precisa durar tanto quanto a sessão; senão os formulários passam a
# falhar silenciosamente depois que o cookie CSRF expira com a sessão ainda válida.
CSRF_TTL_SECONDS = SESSION_TTL_SECONDS
serializer = URLSafeTimedSerializer(settings.auth_secret)
csrf_serializer = URLSafeTimedSerializer(settings.auth_secret, salt="fincore-csrf")

# Escritas que não exigem perfil com permissão de alteração.
WRITE_EXEMPT_PATHS = frozenset({"/login", "/register", "/logout"})
WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

CurrentUser = tuple[User, Membership]


async def enforce_write_permission(request: Request) -> Request | Response:
    """Middleware global: perfis sem permissão de escrita não alteram nada.

    Fica antes de todas as rotas, então uma rota nova já nasce protegida (negar por
    padrão). Requisições sem sessão seguem para a rota, que responde 401/redirect.
    """
    path = request.url.path
    if request.method.upper() not in WRITE_METHODS or path in WRITE_EXEMPT_PATHS:
        return request
    current = await _current_user(request)
    if current is None or can_write(current[1].role):
        return request
    message = "Seu perfil é somente leitura; peça a um proprietário para alterar o acesso."
    if path.startswith("/api/"):
        return Response(
            status_code=403,
            headers={"Content-Type": "application/json; charset=utf-8"},
            description=json.dumps({"error": {"code": "forbidden", "message": message}}),
        )
    return await _forbidden(request, current, message)


async def _forbidden(request: Request, current: CurrentUser | None, message: str) -> Response:
    return await _inertia(
        request, "Forbidden", {"message": message}, current=current, status=403, page_url="/"
    )


def _response(body: str, status: int = 200) -> Response:
    """Resposta de texto simples (erros fora das páginas, como 404 de um contato)."""
    return Response(
        status_code=status,
        headers={"Content-Type": "text/plain; charset=utf-8"},
        body=body,
    )


def _redirect(location: str, status: int = 303) -> Response:
    return Response(status_code=status, headers={"Location": location}, body="")


def _cookie_value(request: Request, name: str) -> str | None:
    cookie = SimpleCookie()
    cookie.load(request.headers.get("cookie") or "")
    morsel = cookie.get(name)
    return morsel.value if morsel else None


def _set_cookie(response: Response, name: str, value: str, max_age: int) -> None:
    response.set_cookie(
        key=name,
        value=value,
        path="/",
        max_age=max_age,
        secure=settings.secure_cookies,
        http_only=name == COOKIE_AUTH,
        same_site="Lax",
    )


def _csrf_cookie(response: Response, token: str) -> None:
    _set_cookie(response, COOKIE_CSRF, csrf_serializer.dumps(token), CSRF_TTL_SECONDS)


def _valid_csrf(request: Request, submitted: str) -> bool:
    cookie_value = _cookie_value(request, COOKIE_CSRF)
    if not cookie_value or not submitted:
        return False
    try:
        cookie_token = csrf_serializer.loads(cookie_value, max_age=CSRF_TTL_SECONDS)
    except BadSignature, SignatureExpired:
        return False
    return secrets.compare_digest(str(cookie_token).encode(), submitted.encode())


def _session_token(user: User, membership: Membership) -> str:
    return serializer.dumps(
        {"uid": str(user.id), "org": str(membership.organization_id), "sv": user.session_version}
    )


def _client_ip(request: Request) -> str | None:
    """IP do cliente; o X-Forwarded-For só é aceito quando vem de um proxy confiável."""
    peer = request.ip_addr
    if peer and settings.is_trusted_proxy(peer):
        forwarded = request.headers.get("x-forwarded-for") or ""
        hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
        for hop in reversed(hops):
            if not settings.is_trusted_proxy(hop):
                return hop
    return peer


async def _current_user(request: Request) -> tuple[User, Membership] | None:
    token = _cookie_value(request, COOKIE_AUTH)
    if not token:
        return None
    try:
        payload = serializer.loads(token, max_age=SESSION_TTL_SECONDS)
    except BadSignature, SignatureExpired:
        return None
    return await session_membership(payload.get("uid"), payload.get("org"), payload.get("sv"))


def _as_route(handler, wrapper):
    # Sem functools.wraps de propósito: o Robyn inspeciona a assinatura do handler e deve
    # enxergar só `request`; __wrapped__ faria o inspect expor também `current`.
    wrapper.__name__ = handler.__name__
    wrapper.__qualname__ = handler.__qualname__
    wrapper.__doc__ = handler.__doc__
    return wrapper


def login_required(handler):
    """Páginas: sem sessão válida, redireciona para /login; senão injeta `current`."""

    async def route(request: Request) -> Response:
        current = await _current_user(request)
        if current is None:
            return _redirect("/login")
        return await handler(request, current)

    return _as_route(handler, route)


def api_login_required(handler):
    """Rotas da API: sem sessão válida, responde 401 JSON; senão injeta `current`."""

    async def route(request: Request) -> Response:
        current = await _current_user(request)
        if current is None:
            return Response(
                status_code=401,
                headers={"Content-Type": "application/json; charset=utf-8"},
                description=json.dumps(
                    {"error": {"code": "unauthenticated", "message": "Sessão necessária."}},
                    ensure_ascii=False,
                ),
            )
        return await handler(request, current)

    return _as_route(handler, route)


# --- Inertia ----------------------------------------------------------------------------


def _errors(error: str | None) -> dict[str, str]:
    """Erros no formato do Inertia (`props.errors`); mensagens gerais ficam em `form`."""
    return {"form": error} if error else {}


async def _inertia(
    request: Request,
    component: str,
    props: dict[str, object],
    *,
    current: CurrentUser | None = None,
    organization: Organization | None = None,
    status: int = 200,
    page_url: str | None = None,
) -> Response:
    """Renderiza um componente React com os props compartilhados por todas as páginas.

    `page_url` é o endereço da tela exibida quando a resposta vem de um POST (erro de
    validação ou resultado), para o navegador não ficar na URL da ação.
    """
    auth = None
    if current is not None:
        user, membership = current
        if organization is None:
            organization = await membership.organization
        auth = {
            "user": {"name": user.full_name, "email": user.email},
            "organization": {"name": organization.name},
            "role": membership.role,
            "role_label": role_label(membership.role),
            "can_write": can_write(membership.role),
            "can_manage_members": can_manage_members(membership.role),
        }
    shared: dict[str, object] = {"auth": auth, "csrf": _csrf_from_auth(request), "errors": {}}
    body_classes = []
    if component.startswith("Auth/"):
        body_classes.append("auth-body")
    if auth is not None and not auth["can_write"]:
        body_classes.append("is-readonly")
    url = page_url if request.method.upper() != "GET" and page_url else None
    return inertia.render(
        request,
        component,
        {**shared, **props},
        status=status,
        url=url,
        body_class=" ".join(body_classes),
    )


# --- Paginação --------------------------------------------------------------------------

PAGE_SIZE = 50
MAX_PAGE = 10_000


@dataclass(frozen=True, slots=True)
class PageInfo:
    number: int
    has_previous: bool
    has_next: bool
    params: dict[str, str]

    def url(self, number: int) -> str:
        return "?" + urlencode({**self.params, "page": number})

    def as_props(self) -> dict[str, object]:
        return {
            "number": self.number,
            "previous_url": self.url(self.number - 1) if self.has_previous else None,
            "next_url": self.url(self.number + 1) if self.has_next else None,
        }


def _page_number(request: Request) -> int:
    try:
        number = int(request.query_params.get("page", "1") or "1")
    except ValueError:
        return 1
    return min(max(number, 1), MAX_PAGE)


async def _paginate(query, request: Request, *, keep: tuple[str, ...] = (), size: int = PAGE_SIZE):
    """Busca uma página (size + 1 linhas para saber se há próxima) e os links de navegação."""
    number = _page_number(request)
    rows = list(await query.offset((number - 1) * size).limit(size + 1))
    params = {key: value for key in keep if (value := request.query_params.get(key, ""))}
    info = PageInfo(number, number > 1, len(rows) > size, params)
    return rows[:size], info


# --- Formulários ------------------------------------------------------------------------


def _form_value(value: object) -> str | None:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str | int | float | Decimal):
        return str(value)
    return None


def _form_data(request: Request) -> dict[str, str]:
    """Campos enviados pelo formulário: JSON (Inertia) ou application/x-www-form-urlencoded.

    O token CSRF pode vir no campo `csrf` ou no cabeçalho `X-CSRF-Token`, que o cliente
    React envia em toda visita.
    """
    body = request.body.decode() if isinstance(request.body, bytes) else request.body
    content_type = (request.headers.get("content-type") or "").lower()
    form: dict[str, str] = {}
    if content_type.startswith("application/json"):
        try:
            payload = json.loads(body or "{}")
        except ValueError:
            payload = {}
        if isinstance(payload, dict):
            for key, value in payload.items():
                text = _form_value(value)
                if text is not None:
                    form[str(key)] = text
    else:
        form = {
            key: values[-1] for key, values in parse_qs(body or "", keep_blank_values=True).items()
        }
    if not form.get("csrf"):
        header_token = request.headers.get("x-csrf-token") or ""
        if header_token:
            form["csrf"] = header_token
    return form


def _form_uuid(form: dict[str, str], key: str, message: str) -> UUID:
    """Lê um UUID do formulário trocando a mensagem técnica por uma em pt-BR."""
    try:
        return UUID(form.get(key, ""))
    except ValueError:
        raise ValueError(message) from None


def _form_date(form: dict[str, str], key: str, message: str) -> date:
    try:
        return date.fromisoformat(form.get(key, ""))
    except ValueError:
        raise ValueError(message) from None


async def _title_from_path(request: Request, organization: Organization) -> FinancialTitle | None:
    try:
        title_id = UUID(request.path_params["title_id"])
    except KeyError, ValueError:
        return None
    return await get_title(organization, title_id)


def _csrf_from_auth(request: Request) -> str:
    cookie_value = _cookie_value(request, COOKIE_CSRF)
    if not cookie_value:
        return ""
    try:
        return csrf_serializer.loads(cookie_value, max_age=CSRF_TTL_SECONDS)
    except BadSignature, SignatureExpired:
        return ""


def _journal_lines_from_form(form: dict[str, str]) -> list[tuple[UUID, Decimal, Decimal]]:
    line_inputs = []
    for index in range(1, 13):
        account_text = form.get(f"account_id_{index}", "")
        debit = parse_line_amount(form.get(f"debit_{index}", ""))
        credit = parse_line_amount(form.get(f"credit_{index}", ""))
        if account_text or debit or credit:
            if not account_text:
                raise ValueError("Selecione uma conta em cada linha preenchida.")
            line_inputs.append((UUID(account_text), debit, credit))
    return line_inputs


# --- Páginas ----------------------------------------------------------------------------


async def _render_accounts(
    request: Request,
    current: CurrentUser,
    organization: Organization,
    error: str | None = None,
    editing_account: FinancialAccount | None = None,
    form: dict[str, str] | None = None,
    *,
    status: int = 200,
) -> Response:
    editing = None
    if editing_account is not None:
        editing = account_row(editing_account, Decimal("0"))
        del editing["balance"]
    return await _inertia(
        request,
        "Accounts",
        {
            "accounts": [
                account_row(account, balance)
                for account, balance in await get_account_balances(
                    organization, include_inactive=True
                )
            ],
            "editing_account": editing,
            "form": clean_form(form),
            "errors": _errors(error),
        },
        current=current,
        organization=organization,
        status=status,
        page_url=f"/accounts/{editing_account.id}/edit" if editing_account else "/accounts",
    )


async def _render_categories(
    request: Request,
    current: CurrentUser,
    organization: Organization,
    error: str | None = None,
    form: dict[str, str] | None = None,
    *,
    status: int = 200,
) -> Response:
    categories = await active_categories(organization)
    return await _inertia(
        request,
        "Categories",
        {
            "categories": [
                {
                    "id": str(category.id),
                    "name": category.name,
                    "parent_id": uuid_text(category.parent_id),
                    "parent_name": category.parent.name if category.parent_id else "",
                    "category_kind": category.category_kind,
                    "transaction_type": category.transaction_type,
                }
                for category in categories
            ],
            "parent_categories": [
                {
                    "id": str(parent.id),
                    "name": parent.name,
                    "transaction_type": parent.transaction_type,
                }
                for parent in await synthetic_root_categories(organization)
            ],
            "form": clean_form(form),
            "errors": _errors(error),
        },
        current=current,
        organization=organization,
        status=status,
        page_url="/categories",
    )


async def _render_counterparties(
    request: Request,
    current: CurrentUser,
    organization: Organization,
    *,
    role: str = "all",
    status: str = "all",
    form: dict[str, str] | None = None,
    error: str | None = None,
    message: str | None = None,
    editing: bool = False,
) -> Response:
    if role not in {"all", "customer", "supplier"}:
        role = "all"
    if status not in {"all", "active", "inactive"}:
        status = "all"
    if form is None:
        form = {
            "person_type": "individual",
            "is_customer": "true" if role == "customer" else "",
            "is_supplier": "true" if role == "supplier" else "",
        }
    number = _page_number(request)
    rows = await list_counterparties(
        organization,
        role=role,
        status=status,
        limit=PAGE_SIZE + 1,
        offset=(number - 1) * PAGE_SIZE,
    )
    contacts = rows[:PAGE_SIZE]
    params = {
        key: value for key in ("role", "status") if (value := request.query_params.get(key, ""))
    }
    pagination = PageInfo(number, number > 1, len(rows) > PAGE_SIZE, params)
    filters = urlencode({"role": role, "status": status})
    return await _inertia(
        request,
        "Contacts",
        {
            "contacts": [
                {
                    "id": str(contact.id),
                    "name": contact.name,
                    "trade_name": contact.trade_name or "",
                    "person_type": contact.person_type,
                    "tax_id": format_tax_id(contact.tax_id),
                    "email": contact.email or "",
                    "phone": contact.phone or "",
                    "is_customer": contact.is_customer,
                    "is_supplier": contact.is_supplier,
                    "is_active": contact.is_active,
                }
                for contact in contacts
            ],
            "pagination": pagination.as_props(),
            "role": role,
            "status": status,
            "form": clean_form(form),
            "editing": editing,
            "message": message or None,
            "errors": _errors(error),
        },
        current=current,
        organization=organization,
        status=400 if error else 200,
        page_url=(
            f"/contacts/{form.get('id')}/edit?{filters}"
            if editing and form.get("id")
            else f"/contacts?{filters}"
        ),
    )


async def _render_transactions(
    request: Request,
    current: CurrentUser,
    organization: Organization,
    error: str | None = None,
    form: dict[str, str] | None = None,
    default_type: str = "income",
    *,
    status: int = 200,
) -> Response:
    transactions, pagination = await _paginate(transactions_query(organization), request)
    rows = []
    for item in transactions:
        row = movement_row(item)
        row["category_name"] = item.category.name if item.category_id else ""
        row["can_settle"] = item.status == "open"
        row["can_reverse"] = (
            item.status != "open"
            and not item.reversal_of_id
            and item.transaction_type in {"income", "expense", "transfer_in", "transfer_out"}
        )
        row["reversal_key"] = str(uuid4())
        rows.append(row)
    return await _inertia(
        request,
        "Transactions",
        {
            "operation_key": str(uuid4()),
            "today": date.today().isoformat(),
            "accounts": [
                account_option(account) for account in await active_accounts(organization)
            ],
            "categories": [
                category_option(category) for category in await analytic_categories(organization)
            ],
            "transactions": rows,
            "pagination": pagination.as_props(),
            "form": clean_form(form) or {"transaction_type": default_type},
            "errors": _errors(error),
        },
        current=current,
        organization=organization,
        status=status,
        page_url="/transactions",
    )


PAYMENT_METHODS = [
    ("bank_transfer", "Transferência"),
    ("pix", "Pix"),
    ("boleto", "Boleto"),
    ("card", "Cartão"),
    ("cash", "Dinheiro"),
    ("other", "Outro"),
]


async def _render_title_register(
    request: Request,
    current: CurrentUser,
    organization: Organization,
    title_type: str,
    error: str | None = None,
    form: dict[str, str] | None = None,
    *,
    status: int = 200,
) -> Response:
    """Renderiza títulos próprios, sem consultar o extrato de transações."""
    query_params = request.query_params
    search = query_params.get("q", "").strip()[:120]
    title_status = query_params.get("status", "open")
    if title_status not in {"open", "partial", "settled", "overdue", "cancelled", "all"}:
        title_status = "open"
    start_raw = query_params.get("due_from", "")
    end_raw = query_params.get("due_to", "")
    try:
        due_from = date.fromisoformat(start_raw) if start_raw else None
        due_to = date.fromisoformat(end_raw) if end_raw else None
    except ValueError:
        due_from = due_to = None
    today = date.today()
    base_query = titles_query(organization, title_type)
    if search:
        from tortoise.expressions import Q

        base_query = base_query.filter(
            Q(description__icontains=search) | Q(counterparty__name__icontains=search)
        )
    if due_from:
        base_query = base_query.filter(due_date__gte=due_from)
    if due_to:
        base_query = base_query.filter(due_date__lte=due_to)
    if title_status in {"open", "partial", "settled", "cancelled"}:
        base_query = base_query.filter(status=title_status)
    elif title_status == "overdue":
        base_query = base_query.filter(status__in=["open", "partial"], due_date__lt=today)
    titles, pagination = await _paginate(
        base_query.select_related("account", "category", "counterparty").order_by(
            "due_date", "-created_at"
        ),
        request,
        keep=("status", "q", "due_from", "due_to"),
    )
    is_payable = title_type == "payable"
    all_titles = await unsettled_titles(organization, title_type)
    all_balances = await title_balances(all_titles)
    overdue_titles = [item for item in all_titles if item.due_date < today]
    balances = await title_balances(titles)
    settlement_ids = await title_ids_with_settlements(item.id for item in titles)
    rows = []
    for item in titles:
        state = (
            "overdue"
            if item.due_date < today and item.status in {"open", "partial"}
            else item.status
        )
        row = title_row(item, balances[item.id], state)
        row["can_settle"] = item.status in {"open", "partial"}
        row["can_cancel"] = item.status == "open" and item.id not in settlement_ids
        row["operation_key"] = str(uuid4())
        rows.append(row)
    target = "/payables" if is_payable else "/receivables"
    return await _inertia(
        request,
        "Titles",
        {
            "title_type": title_type,
            "accounts": [
                account_option(account) for account in await active_accounts(organization)
            ],
            "categories": [
                category_option(category)
                for category in await analytic_categories(
                    organization, "expense" if is_payable else "income"
                )
            ],
            "counterparties": [
                {"name": contact.name, "trade_name": contact.trade_name or ""}
                for contact in await list_counterparties(
                    organization,
                    role="supplier" if is_payable else "customer",
                    status="active",
                )
            ],
            "payment_methods": [list(method) for method in PAYMENT_METHODS],
            "titles": rows,
            "pagination": pagination.as_props(),
            "summary": {
                "title_count": len(titles),
                "open_count": len(all_titles),
                "open_total": money(sum(all_balances.values(), Decimal("0.00"))),
                "overdue_count": len(overdue_titles),
                "overdue_total": money(
                    sum((all_balances[item.id] for item in overdue_titles), Decimal("0.00"))
                ),
            },
            "filters": {
                "q": search,
                "status": title_status,
                "due_from": due_from.isoformat() if due_from else start_raw,
                "due_to": due_to.isoformat() if due_to else end_raw,
            },
            "today": today.isoformat(),
            "form": clean_form(form),
            "errors": _errors(error),
        },
        current=current,
        organization=organization,
        status=status,
        page_url=target,
    )


async def _render_accounting(
    request: Request,
    current: CurrentUser,
    organization: Organization,
    error: str | None = None,
    open_drawer: str | None = None,
    *,
    status: int = 200,
) -> Response:
    entries, pagination = await _paginate(journal_entries_query(organization), request)
    # Todas as linhas dos lançamentos exibidos numa só query (antes: uma por lançamento).
    lines_by_entry = await journal_lines_by_entry(entry.id for entry in entries)
    reversals = await reversed_entry_ids(organization)
    entry_rows = []
    for entry in entries:
        lines = lines_by_entry.get(entry.id, [])
        entry_rows.append(
            {
                "id": str(entry.id),
                "entry_date": iso(entry.entry_date),
                "description": entry.description,
                "status": entry.status,
                "is_reversal": entry.reversal_of_id is not None,
                "is_reversed": entry.id in reversals,
                "debit_total": money(sum((line.debit for line in lines), Decimal("0.00"))),
                "credit_total": money(sum((line.credit for line in lines), Decimal("0.00"))),
                "lines": [
                    {
                        "account_id": str(line.account_id),
                        "account_code": line.account.code,
                        "account_name": line.account.name,
                        "debit": money(line.debit),
                        "credit": money(line.credit),
                    }
                    for line in lines
                ],
            }
        )
    return await _inertia(
        request,
        "Accounting",
        {
            "idempotency_key": str(uuid4()),
            "today": date.today().isoformat(),
            "accounts": [
                ledger_row(account, balance)
                for account, balance in await get_ledger_balances(organization)
            ],
            "entries": entry_rows,
            "pagination": pagination.as_props(),
            "open_drawer": open_drawer,
            "errors": _errors(error),
        },
        current=current,
        organization=organization,
        status=status,
        page_url="/accounting",
    )


async def _render_members(
    request: Request,
    current: CurrentUser,
    organization: Organization,
    *,
    error: str | None = None,
    message: str | None = None,
    form: dict[str, str] | None = None,
    status: int = 200,
) -> Response:
    me = current[1]
    return await _inertia(
        request,
        "Members",
        {
            "members": [
                {
                    "id": str(member.id),
                    "name": member.user.full_name,
                    "email": member.user.email,
                    "role": member.role,
                    "is_active": member.is_active,
                    "is_me": member.id == me.id,
                }
                for member in await list_members(organization)
            ],
            "roles": [[key, label] for key, label in ROLE_LABELS.items()],
            "role_descriptions": ROLE_DESCRIPTIONS,
            "password_rules": PASSWORD_RULES_TEXT,
            "message": message or None,
            "form": clean_form(form),
            "errors": _errors(error),
        },
        current=current,
        organization=organization,
        status=status,
        page_url="/members",
    )
