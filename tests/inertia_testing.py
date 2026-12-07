"""Leitura das respostas Inertia nos testes (HTML da primeira visita ou JSON do cliente)."""

import json
import re

PAGE_SCRIPT = re.compile(
    r'<script data-page="app" type="application/json">(?P<json>.*?)</script>', re.S
)


def inertia_page(response) -> dict:
    """Objeto da página (component, props, url, version) de uma resposta Inertia."""
    if (response.headers.get("x-inertia") or "").lower() == "true":
        return json.loads(response.text)
    match = PAGE_SCRIPT.search(response.text)
    assert match, "a resposta não é uma página Inertia"
    return json.loads(match.group("json"))


def inertia_props(response) -> dict:
    return inertia_page(response)["props"]
