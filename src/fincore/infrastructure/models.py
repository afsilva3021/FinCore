"""Modelos persistentes de identidade, núcleo financeiro, contabilidade e conciliação."""

from decimal import Decimal
from uuid import uuid4

from django.db import models
from django.db.models import CheckConstraint, Q, UniqueConstraint

ZERO = Decimal("0.00")


class Organization(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    name = models.CharField(max_length=160)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)


class User(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    email = models.CharField(max_length=254, unique=True, db_index=True)
    password_hash = models.CharField(max_length=256)
    full_name = models.CharField(max_length=160)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    # Incrementado no logout: invalida todos os tokens de sessão já emitidos.
    session_version = models.IntegerField(default=1)


class LoginThrottle(models.Model):
    """Contador de falhas de login por chave (e-mail ou IP) para bloqueio temporário."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    key = models.CharField(max_length=320, unique=True)
    failures = models.IntegerField(default=0)
    window_started_at = models.DateTimeField()
    locked_until = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(failures__gte=0),
                name="ck_login_throttle_failures",
            ),
        ]


class Membership(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    user = models.ForeignKey(User, related_name="memberships", on_delete=models.CASCADE)
    organization = models.ForeignKey(
        Organization, related_name="memberships", on_delete=models.CASCADE
    )
    role = models.CharField(max_length=32, default="owner")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            UniqueConstraint(fields=["user", "organization"], name="uq_membership_user_org"),
            CheckConstraint(
                condition=Q(role__in=["owner", "finance", "viewer"]),
                name="ck_membership_role",
            ),
        ]


class LedgerAccount(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, related_name="ledger_accounts", on_delete=models.CASCADE
    )
    created_by = models.ForeignKey(
        User, related_name="created_ledger_accounts", on_delete=models.RESTRICT
    )
    parent = models.ForeignKey(
        "self", related_name="children", null=True, blank=True, on_delete=models.RESTRICT
    )
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=160)
    account_type = models.CharField(max_length=16)
    is_synthetic = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            UniqueConstraint(fields=["organization", "code"], name="uq_ledger_account_org_code"),
            CheckConstraint(
                condition=Q(
                    account_type__in=["asset", "liability", "equity", "revenue", "expense"]
                ),
                name="ck_ledger_account_type",
            ),
        ]


class FinancialAccount(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, related_name="financial_accounts", on_delete=models.CASCADE
    )
    created_by = models.ForeignKey(
        User, related_name="created_accounts", on_delete=models.RESTRICT, null=True, blank=True
    )
    ledger_account = models.ForeignKey(
        LedgerAccount,
        related_name="financial_accounts",
        null=True,
        blank=True,
        on_delete=models.RESTRICT,
    )
    name = models.CharField(max_length=120)
    bank_name = models.CharField(max_length=120, null=True, blank=True)
    bank_code = models.CharField(max_length=4, null=True, blank=True)
    branch_number = models.CharField(max_length=30, null=True, blank=True)
    account_number = models.CharField(max_length=30, null=True, blank=True)
    account_type = models.CharField(max_length=20, default="bank")
    currency = models.CharField(max_length=3, default="BRL")
    opening_balance = models.DecimalField(max_digits=15, decimal_places=2, default=ZERO)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            UniqueConstraint(fields=["organization", "name"], name="uq_financial_account_org_name"),
            CheckConstraint(
                condition=Q(account_type__in=["bank", "cash", "wallet"], opening_balance__gte=ZERO),
                name="ck_financial_account",
            ),
        ]


class Category(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, related_name="categories", on_delete=models.CASCADE
    )
    created_by = models.ForeignKey(
        User, related_name="created_categories", on_delete=models.RESTRICT, null=True, blank=True
    )
    ledger_account = models.ForeignKey(
        LedgerAccount,
        related_name="categories",
        null=True,
        blank=True,
        on_delete=models.RESTRICT,
    )
    parent = models.ForeignKey(
        "self", related_name="children", null=True, blank=True, on_delete=models.RESTRICT
    )
    name = models.CharField(max_length=100)
    transaction_type = models.CharField(max_length=12)
    category_kind = models.CharField(max_length=12, default="analytic")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["organization", "name", "transaction_type"],
                name="uq_category_org_name_type",
            ),
            CheckConstraint(
                condition=Q(
                    transaction_type__in=["income", "expense"],
                    category_kind__in=["synthetic", "analytic"],
                ),
                name="ck_category",
            ),
        ]


class FinancialTransaction(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    operation_key = models.UUIDField(unique=True, default=uuid4)
    organization = models.ForeignKey(
        Organization, related_name="transactions", on_delete=models.CASCADE
    )
    account = models.ForeignKey(
        FinancialAccount, related_name="transactions", on_delete=models.RESTRICT
    )
    category = models.ForeignKey(
        Category, related_name="transactions", null=True, blank=True, on_delete=models.RESTRICT
    )
    reversal_of = models.OneToOneField(
        "self",
        related_name="reversal",
        null=True,
        blank=True,
        on_delete=models.RESTRICT,
    )
    created_by = models.ForeignKey(
        User, related_name="financial_transactions", on_delete=models.RESTRICT
    )
    settled_by = models.ForeignKey(
        User,
        related_name="settled_financial_transactions",
        null=True,
        blank=True,
        on_delete=models.RESTRICT,
    )
    transfer_id = models.UUIDField(null=True, blank=True, db_index=True)
    transaction_type = models.CharField(max_length=16)
    description = models.CharField(max_length=240)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    currency = models.CharField(max_length=3, default="BRL")
    competence_date = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    settled_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, default="open")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            CheckConstraint(condition=Q(amount__gt=ZERO), name="ck_transaction_amount_positive"),
            CheckConstraint(
                condition=Q(
                    transaction_type__in=["income", "expense", "transfer_in", "transfer_out"]
                ),
                name="ck_transaction_type",
            ),
            CheckConstraint(
                condition=Q(status__in=["open", "settled"]),
                name="ck_transaction_status",
            ),
            CheckConstraint(
                condition=Q(currency__regex=r"^[A-Z]{3}$"),
                name="ck_transaction_currency",
            ),
        ]


class Counterparty(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, related_name="counterparties", on_delete=models.CASCADE
    )
    name = models.CharField(max_length=160)
    party_type = models.CharField(max_length=12)
    person_type = models.CharField(max_length=12, default="individual")
    trade_name = models.CharField(max_length=150, null=True, blank=True)
    tax_id = models.CharField(max_length=14, null=True, blank=True)
    is_customer = models.BooleanField(default=False)
    is_supplier = models.BooleanField(default=False)
    email = models.CharField(max_length=254, null=True, blank=True)
    phone = models.CharField(max_length=40, null=True, blank=True)
    postal_code = models.CharField(max_length=9, null=True, blank=True)
    street = models.CharField(max_length=160, null=True, blank=True)
    address_number = models.CharField(max_length=20, null=True, blank=True)
    complement = models.CharField(max_length=100, null=True, blank=True)
    district = models.CharField(max_length=100, null=True, blank=True)
    city = models.CharField(max_length=100, null=True, blank=True)
    state = models.CharField(max_length=2, null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["organization", "name", "party_type"],
                name="uq_counterparty_org_name_type",
            ),
            CheckConstraint(
                condition=Q(
                    party_type__in=["customer", "supplier", "other"],
                    person_type__in=["individual", "company"],
                ),
                name="ck_counterparty_types",
            ),
        ]


class FinancialTitle(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, related_name="financial_titles", on_delete=models.CASCADE
    )
    created_by = models.ForeignKey(
        User, related_name="created_financial_titles", on_delete=models.RESTRICT
    )
    counterparty = models.ForeignKey(Counterparty, related_name="titles", on_delete=models.RESTRICT)
    account = models.ForeignKey(FinancialAccount, related_name="titles", on_delete=models.RESTRICT)
    category = models.ForeignKey(
        Category, related_name="titles", null=True, blank=True, on_delete=models.RESTRICT
    )
    installment_group = models.UUIDField(null=True, blank=True, db_index=True)
    # Chave de idempotência da criação (API); fica só na 1ª parcela do grupo.
    operation_key = models.UUIDField(null=True, blank=True, unique=True)
    title_type = models.CharField(max_length=12)
    description = models.CharField(max_length=240)
    document_number = models.CharField(max_length=100, null=True, blank=True)
    document_type = models.CharField(max_length=40, null=True, blank=True)
    document_series = models.CharField(max_length=30, null=True, blank=True)
    cost_center = models.CharField(max_length=120, null=True, blank=True)
    project = models.CharField(max_length=120, null=True, blank=True)
    original_amount = models.DecimalField(max_digits=15, decimal_places=2)
    currency = models.CharField(max_length=3, default="BRL")
    issue_date = models.DateField()
    due_date = models.DateField()
    expected_receipt_date = models.DateField(null=True, blank=True)
    collection_sent_date = models.DateField(null=True, blank=True)
    payment_method = models.CharField(max_length=24, default="other")
    payment_terms = models.CharField(max_length=16, default="cash")
    installment_number = models.IntegerField(default=1)
    installment_count = models.IntegerField(default=1)
    status = models.CharField(max_length=12, default="open")
    barcode = models.CharField(max_length=128, null=True, blank=True)
    beneficiary = models.CharField(max_length=160, null=True, blank=True)
    approver_reference = models.CharField(max_length=160, null=True, blank=True)
    payment_details = models.TextField(null=True, blank=True)
    related_reference = models.CharField(max_length=160, null=True, blank=True)
    charge_reference = models.CharField(max_length=160, null=True, blank=True)
    attachment_reference = models.CharField(max_length=512, null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            CheckConstraint(condition=Q(original_amount__gt=ZERO), name="ck_title_amount_positive"),
            CheckConstraint(
                condition=Q(title_type__in=["payable", "receivable"]),
                name="ck_title_type",
            ),
            CheckConstraint(
                condition=Q(status__in=["open", "partial", "settled", "cancelled"]),
                name="ck_title_status",
            ),
        ]


class TitleSettlement(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, related_name="title_settlements", on_delete=models.CASCADE
    )
    title = models.ForeignKey(FinancialTitle, related_name="settlements", on_delete=models.RESTRICT)
    created_by = models.ForeignKey(
        User, related_name="created_title_settlements", on_delete=models.RESTRICT
    )
    financial_transaction = models.OneToOneField(
        FinancialTransaction,
        related_name="title_settlement",
        on_delete=models.RESTRICT,
    )
    account = models.ForeignKey(
        FinancialAccount, related_name="title_settlements", on_delete=models.RESTRICT
    )
    operation_key = models.UUIDField(unique=True, default=uuid4)
    payment_method = models.CharField(max_length=24)
    amount_applied = models.DecimalField(max_digits=15, decimal_places=2)
    discount = models.DecimalField(max_digits=15, decimal_places=2, default=ZERO)
    interest = models.DecimalField(max_digits=15, decimal_places=2, default=ZERO)
    fine = models.DecimalField(max_digits=15, decimal_places=2, default=ZERO)
    fees = models.DecimalField(max_digits=15, decimal_places=2, default=ZERO)
    net_amount = models.DecimalField(max_digits=15, decimal_places=2)
    paid_on = models.DateField()
    proof_reference = models.CharField(max_length=512, null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(
                    amount_applied__gt=ZERO,
                    net_amount__gt=ZERO,
                    discount__gte=ZERO,
                    interest__gte=ZERO,
                    fine__gte=ZERO,
                    fees__gte=ZERO,
                ),
                name="ck_settlement_amounts",
            ),
        ]


class JournalEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    idempotency_key = models.UUIDField(unique=True, default=uuid4)
    organization = models.ForeignKey(
        Organization, related_name="journal_entries", on_delete=models.CASCADE
    )
    created_by = models.ForeignKey(User, related_name="journal_entries", on_delete=models.RESTRICT)
    reversal_of = models.OneToOneField(
        "self", related_name="reversal", null=True, blank=True, on_delete=models.RESTRICT
    )
    source_transaction = models.OneToOneField(
        FinancialTransaction,
        related_name="journal_entry",
        null=True,
        blank=True,
        on_delete=models.RESTRICT,
    )
    entry_date = models.DateField()
    description = models.CharField(max_length=240)
    status = models.CharField(max_length=12, default="draft")
    created_at = models.DateTimeField(auto_now_add=True)
    posted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(status__in=["draft", "posted"]),
                name="ck_journal_entry_status",
            ),
        ]


class JournalEntryLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    journal_entry = models.ForeignKey(JournalEntry, related_name="lines", on_delete=models.CASCADE)
    account = models.ForeignKey(
        LedgerAccount, related_name="journal_lines", on_delete=models.RESTRICT
    )
    debit = models.DecimalField(max_digits=15, decimal_places=2, default=ZERO)
    credit = models.DecimalField(max_digits=15, decimal_places=2, default=ZERO)
    currency = models.CharField(max_length=3, default="BRL")

    class Meta:
        constraints = [
            CheckConstraint(
                condition=(Q(debit__gt=ZERO, credit=ZERO) | Q(debit=ZERO, credit__gt=ZERO)),
                name="ck_journal_line_one_side",
            ),
        ]


class ImportedStatementTransaction(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, related_name="imported_transactions", on_delete=models.CASCADE
    )
    account = models.ForeignKey(
        FinancialAccount, related_name="imported_transactions", on_delete=models.RESTRICT
    )
    external_id = models.CharField(max_length=128)
    posted_at = models.DateField()
    description = models.CharField(max_length=240)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    currency = models.CharField(max_length=3, default="BRL")
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["account", "external_id"],
                name="uq_imported_statement_account_external_id",
            ),
        ]


class ReconciliationMatch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, related_name="reconciliation_matches", on_delete=models.CASCADE
    )
    statement_transaction = models.OneToOneField(
        ImportedStatementTransaction,
        related_name="match",
        on_delete=models.CASCADE,
    )
    financial_transaction = models.OneToOneField(
        FinancialTransaction,
        related_name="reconciliation_match",
        on_delete=models.RESTRICT,
    )
    matched_by = models.ForeignKey(
        User, related_name="reconciliation_matches", on_delete=models.RESTRICT
    )
    matched_at = models.DateTimeField(auto_now_add=True)


class ReconciliationEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    organization = models.ForeignKey(
        Organization, related_name="reconciliation_events", on_delete=models.CASCADE
    )
    statement_transaction = models.ForeignKey(
        ImportedStatementTransaction,
        related_name="events",
        on_delete=models.RESTRICT,
    )
    financial_transaction = models.ForeignKey(
        FinancialTransaction,
        related_name="reconciliation_events",
        on_delete=models.RESTRICT,
    )
    actor = models.ForeignKey(User, related_name="reconciliation_events", on_delete=models.RESTRICT)
    action = models.CharField(max_length=12)
    occurred_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            CheckConstraint(
                condition=Q(action__in=["matched", "unmatched"]),
                name="ck_reconciliation_action",
            ),
        ]
