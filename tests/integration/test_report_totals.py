import os
from datetime import date
from decimal import Decimal
from uuid import uuid4

import pytest

from fincore.application.finance import (
    create_account,
    create_movement,
    create_transfer,
    reverse_movement,
)
from fincore.application.identity import register_user
from fincore.application.reports import realized_totals, transaction_report
from fincore.infrastructure.models import FinancialTransaction, Membership

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="Configure DATABASE_URL para o PostgreSQL de teste isolado.",
)


def test_reversals_net_out_of_income_and_expense_totals() -> None:
    suffix = uuid4().hex
    user = register_user(
        "Relatório", f"relatorio-{suffix}@example.test", "senha-relatorio-123", "Org Relatório"
    )
    membership = Membership.objects.filter(user=user).first()
    assert membership is not None
    organization = membership.organization
    today = date.today()
    cash = create_account(organization, user, "Caixa", "cash", Decimal("0.00"))
    reserve = create_account(organization, user, "Reserva", "bank", Decimal("0.00"))

    def movement(kind: str, amount: str) -> FinancialTransaction:
        return create_movement(
            organization=organization,
            user=user,
            operation_key=uuid4(),
            account_id=cash.id,
            category_id=None,
            transaction_type=kind,
            description=f"{kind} {amount}",
            amount=Decimal(amount),
            competence_date=today,
            due_date=None,
            settled=True,
        )

    income = movement("income", "1000.00")
    movement("income", "250.00")
    expense = movement("expense", "300.00")
    movement("expense", "40.00")
    reverse_movement(organization, user, income.id, uuid4(), today)
    reverse_movement(organization, user, expense.id, uuid4(), today)
    transfer_id = create_transfer(
        organization=organization,
        user=user,
        operation_key=uuid4(),
        source_id=cash.id,
        target_id=reserve.id,
        amount=Decimal("70.00"),
        description="Transferência",
        competence_date=today,
    )
    transfer_out = FinancialTransaction.objects.get(
        transfer_id=transfer_id, transaction_type="transfer_out"
    )
    reverse_movement(organization, user, transfer_out.id, uuid4(), today)

    # Sem a correção: receitas 1250 + 300 (estorno da despesa) e despesas 340 + 1000.
    assert realized_totals(organization) == (Decimal("250.00"), Decimal("40.00"))
    _, report_income, report_expenses = transaction_report(organization, today, today)
    assert (report_income, report_expenses) == (Decimal("250.00"), Decimal("40.00"))
