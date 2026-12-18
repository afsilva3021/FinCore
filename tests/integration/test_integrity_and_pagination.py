import os
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.db import IntegrityError, OperationalError
from http_testing import AppTestClient
from inertia_testing import inertia_props

from fincore.application.finance import create_account, create_movement
from fincore.application.identity import register_user
from fincore.infrastructure.models import (
    FinancialAccount,
    FinancialTransaction,
    JournalEntryLine,
    Membership,
)
from fincore.presentation.web import COOKIE_AUTH, COOKIE_CSRF, csrf_serializer, serializer

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="Configure DATABASE_URL para o PostgreSQL de teste isolado.",
)


def _setup():
    user = register_user(
        "Pessoa Integridade",
        f"integridade-{uuid4().hex}@example.test",
        "Cavalo-Bateria-42",
        "Org Integridade",
    )
    membership = Membership.objects.get(user=user)
    organization = membership.organization
    account = create_account(organization, user, "Conta", "bank", Decimal("0.00"))
    return user, membership, organization, account


def _movement(organization, user, account, amount: str, days_ago: int = 0):
    return create_movement(
        organization=organization,
        user=user,
        operation_key=uuid4(),
        account_id=account.id,
        category_id=None,
        transaction_type="income",
        description=f"Movimento {days_ago:03d}",
        amount=Decimal(amount),
        competence_date=date.today() - timedelta(days=days_ago),
        due_date=None,
        settled=True,
    )


def test_database_rejects_values_that_bypass_the_application() -> None:
    user, _, organization, account = _setup()
    movement = _movement(organization, user, account, "10.00")
    invalid_writes = [
        lambda: FinancialTransaction.objects.filter(id=movement.id).update(amount=Decimal("-1.00")),
        lambda: FinancialTransaction.objects.filter(id=movement.id).update(status="paid"),
        lambda: FinancialTransaction.objects.filter(id=movement.id).update(transaction_type="gift"),
        lambda: FinancialAccount.objects.filter(id=account.id).update(
            opening_balance=Decimal("-5.00")
        ),
        lambda: Membership.objects.filter(organization=organization).update(role="admin"),
    ]
    for write in invalid_writes:
        with pytest.raises((IntegrityError, OperationalError)):
            write()
    line = JournalEntryLine.objects.filter(journal_entry__organization=organization).first()
    assert line is not None
    with pytest.raises((IntegrityError, OperationalError)):
        JournalEntryLine.objects.filter(id=line.id).update(
            debit=Decimal("5.00"), credit=Decimal("5")
        )


def test_transactions_page_paginates_instead_of_hiding_older_records() -> None:
    user, membership, organization, account = _setup()
    for days_ago in range(55):
        _movement(organization, user, account, "1.00", days_ago)
    token = uuid4().hex
    session = serializer.dumps(
        {"uid": str(user.id), "org": str(organization.id), "sv": user.session_version}
    )
    headers = {"cookie": f"{COOKIE_AUTH}={session}; {COOKIE_CSRF}={csrf_serializer.dumps(token)}"}
    client = AppTestClient()

    first = client.get("/transactions", headers=headers)
    first_props = inertia_props(first)
    first_names = [item["description"] for item in first_props["transactions"]]
    assert len(first_names) == 50
    assert "Movimento 000" in first_names and "Movimento 049" in first_names
    assert "Movimento 050" not in first_names
    assert first_props["pagination"] == {"number": 1, "previous_url": None, "next_url": "?page=2"}

    second = client.get("/transactions", headers=headers, query_params={"page": "2"})
    second_props = inertia_props(second)
    second_names = [item["description"] for item in second_props["transactions"]]
    assert "Movimento 054" in second_names and "Movimento 050" in second_names
    assert "Movimento 049" not in second_names
    assert second_props["pagination"] == {"number": 2, "previous_url": "?page=1", "next_url": None}

    weird = client.get("/transactions", headers=headers, query_params={"page": "abc"})
    assert weird.status_code == 200


def test_dashboard_lists_balances_per_account() -> None:
    user, _, organization, account = _setup()
    _movement(organization, user, account, "125.50")
    session = serializer.dumps(
        {"uid": str(user.id), "org": str(organization.id), "sv": user.session_version}
    )
    page = AppTestClient().get("/dashboard", headers={"cookie": f"{COOKIE_AUTH}={session}"})
    assert page.status_code == 200
    props = inertia_props(page)
    assert [(item["id"], item["balance"]) for item in props["balances"]] == [
        (str(account.id), "125.50")
    ]
    assert props["total_balance"] == "125.50"
    assert props["auth"]["role_label"] == "Proprietário"
