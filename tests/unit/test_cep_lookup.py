import pytest

from fincore.infrastructure import cep_lookup


class StubResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class StubClient:
    payload = {}

    def __init__(self, **kwargs):
        assert kwargs["timeout"] == 5.0
        assert kwargs["follow_redirects"] is False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return None

    def get(self, url):
        assert url == "https://viacep.com.br/ws/01001000/json/"
        return StubResponse(self.payload)


def test_lookup_cep_returns_normalized_address(monkeypatch):
    StubClient.payload = {
        "cep": "01001-000",
        "logradouro": "Praça da Sé",
        "bairro": "Sé",
        "localidade": "São Paulo",
        "uf": "sp",
    }
    monkeypatch.setattr(cep_lookup.httpx, "Client", StubClient)
    assert cep_lookup.lookup_cep("01001-000") == {
        "postal_code": "01001-000",
        "street": "Praça da Sé",
        "district": "Sé",
        "city": "São Paulo",
        "state": "SP",
    }


def test_lookup_cep_rejects_invalid_and_unknown_cep(monkeypatch):
    with pytest.raises(cep_lookup.CepLookupError, match="oito dígitos"):
        cep_lookup.lookup_cep("123")

    StubClient.payload = {"erro": True}
    monkeypatch.setattr(cep_lookup.httpx, "Client", StubClient)
    with pytest.raises(cep_lookup.CepLookupError, match="não encontrado"):
        cep_lookup.lookup_cep("01001000")
