"""Formulários chegam como JSON pelo Inertia ou urlencoded; ambos viram o mesmo dicionário."""

import json
from types import SimpleNamespace

from fincore.presentation.props import clean_form, money
from fincore.presentation.web import _form_data


def _request(body: str, content_type: str, **headers: str) -> SimpleNamespace:
    values = {"content-type": content_type, **{k.replace("_", "-"): v for k, v in headers.items()}}
    return SimpleNamespace(body=body.encode(), headers=values)


def test_inertia_json_body_becomes_text_fields_without_float() -> None:
    payload = {
        "name": "Caixa",
        "amount": "1500.10",
        "is_customer": True,
        "is_supplier": False,
        "category_id": None,
        "installment_count": 3,
        "lines": [1, 2],
    }
    form = _form_data(_request(json.dumps(payload), "application/json"))

    assert form == {
        "name": "Caixa",
        "amount": "1500.10",
        "is_customer": "true",
        "is_supplier": "false",
        "category_id": "",
        "installment_count": "3",
    }


def test_csrf_header_is_used_when_the_body_has_no_token() -> None:
    form = _form_data(_request("{}", "application/json", x_csrf_token="token-do-cabecalho"))

    assert form["csrf"] == "token-do-cabecalho"


def test_csrf_field_in_the_body_takes_precedence() -> None:
    form = _form_data(
        _request("csrf=do-corpo&name=A", "application/x-www-form-urlencoded", x_csrf_token="outro")
    )

    assert form == {"csrf": "do-corpo", "name": "A"}


def test_invalid_json_is_treated_as_an_empty_form() -> None:
    assert _form_data(_request("{quebrado", "application/json")) == {}


def test_money_props_are_decimal_text_and_echoed_forms_hide_secrets() -> None:
    from decimal import Decimal

    assert money(Decimal("1500")) == "1500.00"
    assert money(Decimal("-12.5")) == "-12.50"
    assert money(None) == "0.00"
    assert clean_form({"csrf": "x", "password": "y", "password_confirm": "z", "name": "N"}) == {
        "name": "N"
    }
