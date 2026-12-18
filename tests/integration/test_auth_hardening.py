import os
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from http_testing import AppTestClient
from inertia_testing import inertia_props

from fincore.application.identity import (
    MAX_FAILURES_PER_EMAIL,
    login_with_throttle,
    register_user,
)
from fincore.infrastructure.models import LoginThrottle, User
from fincore.presentation.web import COOKIE_AUTH, COOKIE_CSRF, csrf_serializer

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="Configure DATABASE_URL para o PostgreSQL de teste isolado.",
)

PASSWORD = "Cavalo-Bateria-42"


def _user() -> User:
    return register_user(
        "Pessoa Segura", f"seguranca-{uuid4().hex}@example.test", PASSWORD, "Org Segura"
    )


def test_email_is_locked_after_repeated_failures_even_with_the_right_password() -> None:
    user = _user()
    ip = f"10.0.{uuid4().int % 250}.1"
    for _ in range(MAX_FAILURES_PER_EMAIL):
        assert (login_with_throttle(user.email, "Senha-Errada-123", ip)).session is None

    locked = login_with_throttle(user.email, PASSWORD, ip)
    assert locked.session is None
    assert locked.locked_minutes > 0


def test_unknown_email_is_locked_the_same_way_as_a_real_one() -> None:
    email = f"inexistente-{uuid4().hex}@example.test"
    for _ in range(MAX_FAILURES_PER_EMAIL):
        login_with_throttle(email, "Qualquer-Senha-1", None)
    assert (login_with_throttle(email, "Qualquer-Senha-1", None)).locked_minutes > 0


def test_lock_expires_and_success_clears_the_counter() -> None:
    user = _user()
    for _ in range(MAX_FAILURES_PER_EMAIL):
        login_with_throttle(user.email, "Senha-Errada-123", None)
    past = datetime.now(UTC) - timedelta(hours=1)
    LoginThrottle.objects.filter(key=f"email:{user.email}").update(
        locked_until=past, window_started_at=past
    )

    result = login_with_throttle(user.email, PASSWORD, None)
    assert result.session is not None
    assert not LoginThrottle.objects.filter(key=f"email:{user.email}").exists()


def test_login_page_answers_429_while_locked() -> None:
    user = _user()
    for _ in range(MAX_FAILURES_PER_EMAIL):
        login_with_throttle(user.email, "Senha-Errada-123", None)
    token = uuid4().hex
    response = AppTestClient().post(
        "/login",
        headers={
            "cookie": f"{COOKIE_CSRF}={csrf_serializer.dumps(token)}",
            "content-type": "application/x-www-form-urlencoded",
        },
        body=urlencode({"csrf": token, "email": user.email, "password": PASSWORD}),
    )
    assert response.status_code == 429
    assert inertia_props(response)["errors"]["form"].startswith("Muitas tentativas de login")


def test_logout_revokes_a_copied_session_cookie() -> None:
    user = _user()
    result = login_with_throttle(user.email, PASSWORD, None)
    assert result.session is not None
    from fincore.presentation.web import _session_token

    session = _session_token(*result.session)
    token = uuid4().hex
    cookies = f"{COOKIE_AUTH}={session}; {COOKIE_CSRF}={csrf_serializer.dumps(token)}"
    client = AppTestClient()

    before = client.get("/dashboard", headers={"cookie": cookies})
    assert before.status_code == 200
    client.post(
        "/logout",
        headers={"cookie": cookies, "content-type": "application/x-www-form-urlencoded"},
        body=f"csrf={token}",
    )
    after = client.get("/dashboard", headers={"cookie": cookies})
    assert after.status_code == 303
    assert after.headers.get("location") == "/login"


def test_every_page_carries_security_headers() -> None:
    response = AppTestClient().get("/login")
    assert response.headers.get("x-frame-options") == "DENY"
    assert response.headers.get("x-content-type-options") == "nosniff"
    policy = response.headers.get("content-security-policy") or ""
    assert "frame-ancestors 'none'" in policy
    assert "unsafe-inline" not in policy
