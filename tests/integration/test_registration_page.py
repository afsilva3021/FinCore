import os
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from http_testing import AppTestClient
from inertia_testing import inertia_page, inertia_props

from fincore.infrastructure.models import User
from fincore.presentation.web import COOKIE_CSRF, csrf_serializer

pytestmark = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="Configure DATABASE_URL para o PostgreSQL de teste isolado.",
)


def _submit(**fields: str):
    token = uuid4().hex
    headers = {
        "cookie": f"{COOKIE_CSRF}={csrf_serializer.dumps(token)}",
        "content-type": "application/x-www-form-urlencoded",
    }
    body = urlencode({"csrf": token, **fields})
    client = AppTestClient()
    return client.post("/register", headers=headers, body=body)


def _fields(email: str, password: str, confirm: str) -> dict[str, str]:
    return {
        "full_name": "Pessoa Cadastro",
        "organization": "Org Cadastro",
        "email": email,
        "password": password,
        "password_confirm": confirm,
    }


def test_registration_requires_matching_confirmation_and_keeps_typed_fields() -> None:
    email = f"confirmacao-{uuid4().hex}@example.test"
    response = _submit(**_fields(email, "Cavalo-Bateria-42", "Cavalo-Bateria-43"))

    assert response.status_code == 400
    props = inertia_props(response)
    assert props["errors"] == {"form": "A confirmação de senha não confere com a senha."}
    assert props["form"] == {
        "full_name": "Pessoa Cadastro",
        "email": email,
        "organization": "Org Cadastro",
    }
    assert "Cavalo-Bateria-4" not in response.text
    assert not User.objects.filter(email=email).exists()


def test_registration_rejects_weak_password_on_the_server() -> None:
    email = f"fraca-{uuid4().hex}@example.test"
    response = _submit(**_fields(email, "senhafracademais", "senhafracademais"))

    assert response.status_code == 400
    assert "3 destes tipos" in inertia_props(response)["errors"]["form"]
    assert not User.objects.filter(email=email).exists()


def test_registration_with_strong_confirmed_password_creates_the_account() -> None:
    email = f"forte-{uuid4().hex}@example.test"
    response = _submit(**_fields(email, "Cavalo-Bateria-42", "Cavalo-Bateria-42"))

    assert response.status_code == 303
    assert response.headers.get("location") == "/dashboard"
    assert User.objects.filter(email=email).exists()


def test_registration_page_asks_for_password_confirmation() -> None:
    page = AppTestClient().get("/register")

    assert page.status_code == 200
    assert inertia_page(page)["component"] == "Auth/Register"
    assert "pelo menos 3 destes tipos" in inertia_props(page)["password_rules"]
