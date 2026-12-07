"""Conversão de entidades em props das páginas React (dados simples para o Inertia).

Dinheiro sai como texto decimal com duas casas (``"1500.00"``) para não passar por ``float``
no navegador; datas saem em ISO 8601. Só são lidas relações já carregadas pelas consultas.
"""

from datetime import date
from decimal import Decimal
from uuid import UUID

from fincore.infrastructure.models import (
    Category,
    FinancialAccount,
    FinancialTitle,
    FinancialTransaction,
    LedgerAccount,
)

INCOME_TYPES = frozenset({"income", "transfer_in"})


def money(value: Decimal | None) -> str:
    return format(value if value is not None else Decimal("0"), ".2f")


def iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


def uuid_text(value: UUID | None) -> str | None:
    return str(value) if value else None


def format_tax_id(value: str | None) -> str:
    if not value:
        return "—"
    digits = "".join(character for character in value if character.isdigit())
    if len(digits) == 11:
        return f"{digits[:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:]}"
    if len(digits) == 14:
        return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"
    return value


def account_option(account: FinancialAccount) -> dict[str, object]:
    return {"id": str(account.id), "name": account.name}


def account_row(account: FinancialAccount, balance: Decimal) -> dict[str, object]:
    return {
        "id": str(account.id),
        "name": account.name,
        "bank_name": account.bank_name or "",
        "bank_code": account.bank_code or "",
        "branch_number": account.branch_number or "",
        "account_number": account.account_number or "",
        "account_type": account.account_type,
        "currency": account.currency,
        "is_active": account.is_active,
        "balance": money(balance),
    }


def category_option(category: Category) -> dict[str, object]:
    """Categoria analítica para selects; a categoria superior precisa vir de select_related."""
    parent = category.parent if category.parent_id else None
    return {
        "id": str(category.id),
        "name": category.name,
        "parent_name": parent.name if parent else "",
        "transaction_type": category.transaction_type,
    }


def movement_row(item: FinancialTransaction) -> dict[str, object]:
    return {
        "id": str(item.id),
        "description": item.description,
        "transaction_type": item.transaction_type,
        "account_name": item.account.name,
        "competence_date": iso(item.competence_date),
        "status": item.status,
        "amount": money(item.amount),
        "is_inflow": item.transaction_type in INCOME_TYPES,
    }


def title_row(item: FinancialTitle, balance: Decimal, state: str) -> dict[str, object]:
    if item.document_number:
        parts = (
            item.document_type or "Documento",
            item.document_series or "",
            item.document_number,
        )
        reference = " ".join(part for part in parts if part)
    else:
        reference = str(item.id).upper()[:8]
    return {
        "id": str(item.id),
        "reference": reference,
        "description": item.description,
        "installment_number": item.installment_number,
        "installment_count": item.installment_count,
        "counterparty_name": item.counterparty.name,
        "party_type": item.counterparty.party_type,
        "related_reference": item.related_reference or "",
        "category_name": item.category.name if item.category_id else "",
        "account_id": str(item.account_id),
        "account_name": item.account.name,
        "issue_date": iso(item.issue_date),
        "due_date": iso(item.due_date),
        "original_amount": money(item.original_amount),
        "balance": money(balance),
        "status": item.status,
        "state": state,
        "payment_method": item.payment_method,
    }


def ledger_row(account: LedgerAccount, balance: Decimal) -> dict[str, object]:
    return {
        "id": str(account.id),
        "code": account.code,
        "name": account.name,
        "account_type": account.account_type,
        "is_synthetic": account.is_synthetic,
        "parent_id": uuid_text(account.parent_id),
        "balance": money(balance),
    }


def clean_form(form: dict[str, str] | None, *, drop: tuple[str, ...] = ()) -> dict[str, str]:
    """Campos digitados que voltam ao formulário após um erro; token e senhas nunca voltam."""
    hidden = {"csrf", "password", "password_confirm", *drop}
    return {key: value for key, value in (form or {}).items() if key not in hidden}
