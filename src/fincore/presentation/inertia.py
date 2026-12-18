"""Adaptador do protocolo Inertia.js (v3) para o Django.

Este módulo implementa o protocolo documentado em https://inertiajs.com/the-protocol:

- primeira visita: HTML completo com o objeto da página num ``<script type="application/json">``
  (não executável, compatível com a CSP sem ``unsafe-inline``) e os assets do Vite;
- visitas seguintes (cabeçalho ``X-Inertia``): só o JSON da página, com ``X-Inertia: true``;
- versão de assets diferente numa visita GET: ``409`` com ``X-Inertia-Location`` para o
  navegador recarregar a página inteira;
- recarga parcial (``X-Inertia-Partial-Data``/``X-Inertia-Partial-Except``): devolve só os
  props pedidos.

Os props são dados simples (str, int, bool, listas e dicts). Dinheiro vai como texto decimal
(``"1500.00"``), nunca ``float``.
"""

import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from django.http import HttpRequest, HttpResponse
from django.template.loader import render_to_string

logger = logging.getLogger("fincore.inertia")

ROOT_DIR = Path(__file__).parents[3]
BUILD_DIR = ROOT_DIR / "static" / "build"
MANIFEST_PATH = BUILD_DIR / ".vite" / "manifest.json"
BUILD_URL = "/static/build/"
ENTRY_POINT = "src/main.jsx"
ROOT_ELEMENT_ID = "app"


@dataclass(frozen=True, slots=True)
class Assets:
    """Arquivos gerados pelo Vite para a entrada da aplicação React."""

    script: str | None
    styles: tuple[str, ...]
    preloads: tuple[str, ...]
    version: str


_cache: dict[str, object] = {"mtime": None, "assets": None}


def _collect_chunk(
    manifest: dict[str, dict], key: str, styles: list[str], preloads: list[str], seen: set[str]
) -> None:
    if key in seen or key not in manifest:
        return
    seen.add(key)
    chunk = manifest[key]
    for css in chunk.get("css", []):
        if BUILD_URL + css not in styles:
            styles.append(BUILD_URL + css)
    for imported in chunk.get("imports", []):
        imported_file = manifest.get(imported, {}).get("file")
        if imported_file and BUILD_URL + imported_file not in preloads:
            preloads.append(BUILD_URL + imported_file)
        _collect_chunk(manifest, imported, styles, preloads, seen)


def load_assets(manifest_path: Path = MANIFEST_PATH) -> Assets:
    """Lê o manifesto do Vite; relê apenas quando o arquivo muda (``vite build --watch``)."""
    try:
        mtime = manifest_path.stat().st_mtime
    except FileNotFoundError:
        if _cache["mtime"] != "missing":
            logger.warning(
                "Manifesto do Vite ausente em %s; rode `npm --prefix frontend run build`.",
                manifest_path,
            )
            _cache.update(mtime="missing", assets=Assets(None, (), (), "sem-build"))
        return _cache["assets"]  # type: ignore[return-value]
    if _cache["mtime"] == (manifest_path, mtime):
        return _cache["assets"]  # type: ignore[return-value]
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    entry = manifest.get(ENTRY_POINT, {})
    styles: list[str] = []
    preloads: list[str] = []
    _collect_chunk(manifest, ENTRY_POINT, styles, preloads, set())
    assets = Assets(
        script=BUILD_URL + entry["file"] if entry.get("file") else None,
        styles=tuple(styles),
        preloads=tuple(preloads),
        version=hashlib.sha256(raw).hexdigest()[:16],
    )
    _cache.update(mtime=(manifest_path, mtime), assets=assets)
    return assets


def request_url(request: HttpRequest) -> str:
    """Caminho e query string da requisição, como o navegador os vê."""
    return request.get_full_path() or "/"


def is_inertia_request(request: HttpRequest) -> bool:
    return (request.headers.get("X-Inertia") or "").lower() == "true"


def version_conflict(request: HttpRequest) -> HttpResponse | None:
    """Assets novos publicados: pede ao cliente uma visita completa (409 + X-Inertia-Location)."""
    if (request.method or "").upper() != "GET" or not is_inertia_request(request):
        return None
    client_version = request.headers.get("X-Inertia-Version")
    if client_version is None or client_version == load_assets().version:
        return None
    response = HttpResponse("", status=409)
    response["X-Inertia-Location"] = request_url(request)
    response["Vary"] = "X-Inertia"
    return response


def _partial_props(request: HttpRequest, component: str, props: dict[str, object]) -> dict:
    if request.headers.get("X-Inertia-Partial-Component") != component:
        return props
    only = request.headers.get("X-Inertia-Partial-Data")
    except_ = request.headers.get("X-Inertia-Partial-Except")
    if only:
        wanted = {name.strip() for name in only.split(",")} | {"errors"}
        props = {key: value for key, value in props.items() if key in wanted}
    if except_:
        skipped = {name.strip() for name in except_.split(",")} - {"errors"}
        props = {key: value for key, value in props.items() if key not in skipped}
    return props


def _json_for_script(data: object) -> str:
    """JSON seguro dentro de <script>: '<', '>' e '&' viram escapes Unicode."""
    return (
        json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def page_object(
    request: HttpRequest, component: str, props: dict[str, object], url: str | None = None
) -> dict[str, object]:
    return {
        "component": component,
        "props": _partial_props(request, component, props),
        "url": url or request_url(request),
        "version": load_assets().version,
        "encryptHistory": False,
        "clearHistory": False,
    }


def render(
    request: HttpRequest,
    component: str,
    props: dict[str, object],
    *,
    status: int = 200,
    url: str | None = None,
    body_class: str = "",
) -> HttpResponse:
    """Resposta Inertia: JSON para visitas do cliente, HTML completo na primeira visita."""
    page = page_object(request, component, props, url)
    if is_inertia_request(request):
        response = HttpResponse(
            json.dumps(page, ensure_ascii=False),
            status=status,
            content_type="application/json; charset=utf-8",
        )
        response["X-Inertia"] = "true"
        response["Vary"] = "X-Inertia"
        response["Cache-Control"] = "no-store"
        return response
    assets = load_assets()
    html = render_to_string(
        "app.html",
        {
            "page_json": _json_for_script(page),
            "element_id": ROOT_ELEMENT_ID,
            "assets": assets,
            "body_class": body_class,
        },
    )
    response = HttpResponse(html, status=status, content_type="text/html; charset=utf-8")
    response["Vary"] = "X-Inertia"
    response["Cache-Control"] = "no-store"
    return response
