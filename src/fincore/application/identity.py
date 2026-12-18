"""Casos de uso de cadastro e autenticação."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError
from django.db import connection, transaction
from django.db.models import F

from fincore.infrastructure.models import (
    LedgerAccount,
    LoginThrottle,
    Membership,
    Organization,
    User,
)

password_hasher = PasswordHasher()
# Hash de uma senha aleatória: verificar contra ele quando o e-mail não existe faz a
# resposta levar o mesmo tempo, sem revelar quais e-mails estão cadastrados.
_DUMMY_HASH = password_hasher.hash("fincore-dummy-password-for-constant-time")

LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_LOCK = timedelta(minutes=15)
MAX_FAILURES_PER_EMAIL = 5
MAX_FAILURES_PER_IP = 20

PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128
PASSWORD_RULES_TEXT = (
    "Use de 12 a 128 caracteres, combinando pelo menos 3 destes tipos: letra minúscula, "
    "letra maiúscula, número e símbolo."
)


def password_problems(password: str, *, email: str = "", full_name: str = "") -> list[str]:
    """Lista os motivos pelos quais a senha não é aceita (lista vazia = senha válida)."""
    problems: list[str] = []
    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        problems.append("A senha deve ter de 12 a 128 caracteres.")
    classes = sum(
        (
            any(char.islower() for char in password),
            any(char.isupper() for char in password),
            any(char.isdigit() for char in password),
            any(not char.isalnum() for char in password),
        )
    )
    if classes < 3:
        problems.append(
            "Combine pelo menos 3 destes tipos: letra minúscula, letra maiúscula, número e símbolo."
        )
    if len(set(password)) < 5:
        problems.append("A senha repete poucos caracteres diferentes; escolha uma mais variada.")
    lowered = password.lower()
    personal = [email.split("@")[0].lower()] + [part.lower() for part in full_name.split()]
    if any(len(item) >= 4 and item in lowered for item in personal):
        problems.append("A senha não pode conter seu nome ou a parte inicial do seu e-mail.")
    return problems


def validate_password(password: str, *, email: str = "", full_name: str = "") -> None:
    problems = password_problems(password, email=email, full_name=full_name)
    if problems:
        raise ValueError(" ".join(problems))


def register_user(full_name: str, email: str, password: str, organization_name: str) -> User:
    """Cria uma organização e seu usuário proprietário."""
    if (
        not full_name
        or len(full_name) > 160
        or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email)
        or len(email) > 254
        or not organization_name
        or len(organization_name) > 160
    ):
        raise ValueError("Confira nome, e-mail e organização.")
    validate_password(password, email=email, full_name=full_name)

    with transaction.atomic():
        organization = Organization.objects.create(name=organization_name)
        user = User.objects.create(
            full_name=full_name,
            email=email.lower(),
            password_hash=password_hasher.hash(password),
        )
        Membership.objects.create(user=user, organization=organization, role="owner")
        LedgerAccount.objects.bulk_create(
            [
                LedgerAccount(
                    organization=organization,
                    created_by=user,
                    code="SYS-REV",
                    name="Receitas sem categoria",
                    account_type="revenue",
                ),
                LedgerAccount(
                    organization=organization,
                    created_by=user,
                    code="SYS-EXP",
                    name="Despesas sem categoria",
                    account_type="expense",
                ),
                LedgerAccount(
                    organization=organization,
                    created_by=user,
                    code="SYS-EQUITY",
                    name="Patrimônio de abertura",
                    account_type="equity",
                ),
            ]
        )
    return user


def authenticate(email: str, password: str) -> tuple[User, Membership] | None:
    """Valida credenciais e retorna a primeira organização ativa do usuário."""
    user = User.objects.filter(email=email.lower(), is_active=True).first()
    try:
        password_hasher.verify(user.password_hash if user else _DUMMY_HASH, password)
    except VerifyMismatchError, VerificationError:
        return None
    if user is None:
        return None
    membership = (
        Membership.objects.filter(user=user, is_active=True, organization__is_active=True)
        .select_related("organization")
        .first()
    )
    if membership is None:
        return None
    return user, membership


@dataclass(frozen=True, slots=True)
class LoginResult:
    session: tuple[User, Membership] | None
    locked_minutes: int = 0


def _throttle_keys(email: str, ip: str | None) -> list[tuple[str, int]]:
    keys = [(f"email:{email.strip().lower()[:300]}", MAX_FAILURES_PER_EMAIL)]
    if ip:
        keys.append((f"ip:{ip[:300]}", MAX_FAILURES_PER_IP))
    return keys


def _locked_minutes(keys: list[tuple[str, int]], now: datetime) -> int:
    rows = list(
        LoginThrottle.objects.filter(
            key__in=[key for key, _ in keys], locked_until__gt=now
        ).values_list("locked_until", flat=True)
    )
    if not rows:
        return 0
    remaining = max(rows) - now
    return max(1, int(remaining.total_seconds() // 60) + 1)


def _register_failure(keys: list[tuple[str, int]], now: datetime) -> None:
    table = connection.ops.quote_name(LoginThrottle._meta.db_table)
    with transaction.atomic():
        for key, limit in keys:
            # Upsert evita corrida entre duas primeiras falhas simultâneas na mesma chave.
            with connection.cursor() as cursor:
                cursor.execute(
                    f"INSERT INTO {table} (id, key, failures, window_started_at, updated_at) "
                    "VALUES (%s, %s, 0, %s, %s) ON CONFLICT (key) DO NOTHING",
                    [str(uuid4()), key, now, now],
                )
            throttle = LoginThrottle.objects.select_for_update().get(key=key)
            if now - throttle.window_started_at > LOGIN_WINDOW:
                throttle.failures = 0
                throttle.window_started_at = now
                throttle.locked_until = None
            throttle.failures += 1
            if throttle.failures >= limit:
                throttle.locked_until = now + LOGIN_LOCK
            throttle.save()


def login_with_throttle(email: str, password: str, ip: str | None) -> LoginResult:
    """Autentica com bloqueio temporário após falhas repetidas por e-mail ou por IP.

    O bloqueio vale para o e-mail digitado mesmo que ele não exista, então a resposta
    não revela se a conta está cadastrada. Um login bem-sucedido zera o contador do e-mail.
    """
    now = datetime.now(UTC)
    keys = _throttle_keys(email, ip)
    locked = _locked_minutes(keys, now)
    if locked:
        return LoginResult(session=None, locked_minutes=locked)
    session = authenticate(email.strip(), password)
    if session is None:
        _register_failure(keys, now)
        locked = _locked_minutes(keys, now)
        return LoginResult(session=None, locked_minutes=locked)
    LoginThrottle.objects.filter(key=keys[0][0]).delete()
    return LoginResult(session=session)


def revoke_sessions(user: User) -> None:
    """Invalida todos os tokens de sessão do usuário (logout em todos os dispositivos)."""
    User.objects.filter(id=user.id).update(session_version=F("session_version") + 1)
