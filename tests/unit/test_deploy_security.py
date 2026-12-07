from dataclasses import replace
from ipaddress import ip_network
from types import SimpleNamespace

import pytest
from robyn.testing import TestClient as RobynTestClient

from fincore.app import app
from fincore.config.settings import DEFAULT_AUTH_SECRET, Settings, _networks, startup_problems
from fincore.infrastructure.db_roles import validate_role_settings

STRONG_SECRET = "k" * 20 + "Z9-" + "x" * 20


def _settings(host: str, secret: str) -> Settings:
    return replace(Settings(), host=host, auth_secret=secret)


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1"])
def test_local_development_may_use_the_default_secret(host: str) -> None:
    assert startup_problems(_settings(host, DEFAULT_AUTH_SECRET)) == []


@pytest.mark.parametrize("secret", [DEFAULT_AUTH_SECRET, "curto-demais"])
def test_exposed_app_refuses_default_or_short_secret(secret: str) -> None:
    problems = startup_problems(_settings("0.0.0.0", secret))
    assert problems and "AUTH_SECRET" in problems[0]


def test_exposed_app_starts_with_a_strong_secret() -> None:
    assert startup_problems(_settings("0.0.0.0", STRONG_SECRET)) == []


def test_app_db_role_must_differ_from_owner_and_have_a_long_password() -> None:
    validate_role_settings("fincore_app", "senha-do-app-bem-longa", "fincore")
    with pytest.raises(ValueError, match="diferente"):
        validate_role_settings("fincore", "senha-do-app-bem-longa", "fincore")
    with pytest.raises(ValueError, match="16"):
        validate_role_settings("fincore_app", "curta", "fincore")
    with pytest.raises(ValueError, match="minúsculas"):
        validate_role_settings('app"; DROP ROLE x; --', "senha-do-app-bem-longa", "fincore")


def _production(**changes: object) -> Settings:
    base = replace(
        Settings(),
        host="0.0.0.0",
        environment="production",
        auth_secret=STRONG_SECRET,
        secure_cookies=True,
        trusted_proxies=_networks("172.30.0.10"),
        database_password="senha-forte-do-banco-de-producao",
    )
    return replace(base, **changes)


def test_production_with_https_proxy_and_strong_secrets_starts() -> None:
    assert startup_problems(_production()) == []


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"secure_cookies": False}, "SECURE_COOKIES"),
        ({"trusted_proxies": ()}, "TRUSTED_PROXIES"),
        ({"database_password": "change-me-app-locally"}, ".env.example"),
        ({"host": "127.0.0.1", "auth_secret": DEFAULT_AUTH_SECRET}, "AUTH_SECRET"),
    ],
)
def test_production_refuses_each_unsafe_setting(change: dict, expected: str) -> None:
    problems = startup_problems(_production(**change))
    assert any(expected in problem for problem in problems), problems


def test_unknown_environment_name_is_refused() -> None:
    assert startup_problems(replace(Settings(), environment="prod"))


def test_trusted_proxies_accept_ips_and_cidr_ranges() -> None:
    config = replace(Settings(), trusted_proxies=_networks("172.30.0.0/24, 10.0.0.5"))

    assert config.trusted_proxies == (ip_network("172.30.0.0/24"), ip_network("10.0.0.5/32"))
    assert config.is_trusted_proxy("172.30.0.10")
    assert config.is_trusted_proxy("10.0.0.5")
    assert not config.is_trusted_proxy("10.0.0.6")
    assert not config.is_trusted_proxy("não-é-ip")
    assert not config.is_trusted_proxy(None)


def test_forwarded_client_ip_is_only_read_behind_a_trusted_proxy(monkeypatch) -> None:
    from fincore.presentation import web

    monkeypatch.setattr(
        web, "settings", replace(Settings(), trusted_proxies=_networks("172.30.0.0/24"))
    )

    def request(peer: str, forwarded: str) -> SimpleNamespace:
        return SimpleNamespace(ip_addr=peer, headers={"x-forwarded-for": forwarded})

    assert web._client_ip(request("172.30.0.10", "203.0.113.7")) == "203.0.113.7"
    assert web._client_ip(request("172.30.0.10", "1.1.1.1, 203.0.113.7")) == "203.0.113.7"
    assert web._client_ip(request("198.51.100.2", "203.0.113.7")) == "198.51.100.2"


def test_closed_registration_hides_the_page_and_refuses_posts(monkeypatch) -> None:
    from inertia_testing import inertia_props

    from fincore.presentation.routes import auth

    monkeypatch.setattr(auth, "settings", replace(Settings(), allow_registration=False))
    client = RobynTestClient(app)

    page = client.get("/register")
    post = client.post("/register", body="full_name=X", headers={"content-type": "x"})
    login = client.get("/login")

    assert page.status_code == 303 and page.headers.get("location") == "/login"
    assert post.status_code == 403
    assert inertia_props(login)["registration_open"] is False
