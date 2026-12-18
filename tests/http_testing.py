"""Cliente HTTP de teste baseado em django.test.Client."""

from http.cookies import SimpleCookie

from django.test import Client


class AppTestClient:
    """Wrapper fino sobre django.test.Client com suporte direto a `body` e `cookie` em headers."""

    def __init__(self) -> None:
        self._client = Client()

    def _prepare_headers(self, headers: dict[str, str] | None) -> tuple[dict[str, str], str | None]:
        extra: dict[str, str] = {}
        content_type: str | None = None
        for key, value in (headers or {}).items():
            lower = key.lower()
            if lower == "cookie":
                cookie = SimpleCookie()
                cookie.load(value)
                for name, morsel in cookie.items():
                    self._client.cookies[name] = morsel.value
            elif lower == "content-type":
                content_type = value
            else:
                extra[key] = value
        return extra, content_type

    def get(
        self,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        query_params: dict[str, str] | None = None,
    ):
        self._client.cookies.clear()
        extra, _ = self._prepare_headers(headers)
        return self._client.get(path, data=query_params or None, headers=extra)

    def post(
        self,
        path: str,
        *,
        headers: dict[str, str] | None = None,
        body: str | bytes = "",
        json_data: object | None = None,
    ):
        self._client.cookies.clear()
        extra, content_type = self._prepare_headers(headers)
        if json_data is not None:
            import json

            data = json.dumps(json_data).encode("utf-8")
            content_type = content_type or "application/json"
        else:
            data = body.encode("utf-8") if isinstance(body, str) else body
        return self._client.post(
            path,
            data=data,
            content_type=content_type or "application/octet-stream",
            headers=extra,
        )
