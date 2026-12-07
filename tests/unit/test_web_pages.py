import json
from pathlib import Path

from inertia_testing import inertia_page, inertia_props
from robyn.testing import TestClient as RobynTestClient

from fincore.app import app
from fincore.presentation import inertia

FRONTEND = Path(__file__).parents[2] / "frontend" / "src"


def _frontend_source(*parts: str) -> str:
    return (FRONTEND.joinpath(*parts)).read_text()


def test_login_page_renders_the_inertia_root_with_csrf_token() -> None:
    response = RobynTestClient(app).get("/login")

    assert response.status_code == 200
    assert 'lang="pt-BR"' in response.text
    assert '<div id="app"></div>' in response.text
    assert response.headers.get("vary") == "X-Inertia"
    page = inertia_page(response)
    assert page["component"] == "Auth/Login"
    assert page["url"] == "/login"
    assert page["props"]["auth"] is None
    assert page["props"]["csrf"]


def test_registration_page_sends_password_rules_and_no_typed_values() -> None:
    response = RobynTestClient(app).get("/register")

    assert response.status_code == 200
    page = inertia_page(response)
    assert page["component"] == "Auth/Register"
    assert "pelo menos 3 destes tipos" in page["props"]["password_rules"]
    assert page["props"]["form"] == {}


def test_inertia_visit_returns_json_with_protocol_headers() -> None:
    assets = inertia.load_assets()
    response = RobynTestClient(app).get(
        "/login", headers={"X-Inertia": "true", "X-Inertia-Version": assets.version}
    )

    assert response.status_code == 200
    assert response.headers.get("x-inertia") == "true"
    assert response.headers.get("vary") == "X-Inertia"
    assert (response.headers.get("content-type") or "").startswith("application/json")
    page = json.loads(response.text)
    assert page["component"] == "Auth/Login"
    assert page["version"] == assets.version


def test_outdated_assets_force_a_full_page_reload() -> None:
    response = RobynTestClient(app).get(
        "/login?next=1", headers={"X-Inertia": "true", "X-Inertia-Version": "versao-antiga"}
    )

    assert response.status_code == 409
    assert response.headers.get("x-inertia-location") == "/login?next=1"


def test_unauthenticated_inertia_visit_is_redirected_to_login() -> None:
    response = RobynTestClient(app).get("/dashboard", headers={"X-Inertia": "true"})

    assert response.status_code == 303
    assert response.headers.get("location") == "/login"


def test_partial_reload_returns_only_requested_props() -> None:
    response = RobynTestClient(app).get(
        "/register",
        headers={
            "X-Inertia": "true",
            "X-Inertia-Version": inertia.load_assets().version,
            "X-Inertia-Partial-Component": "Auth/Register",
            "X-Inertia-Partial-Data": "password_rules",
        },
    )

    assert set(inertia_props(response)) == {"password_rules", "errors"}


def test_page_json_cannot_close_the_script_element() -> None:
    encoded = inertia._json_for_script({"text": "</script><script>alert(1)</script> & <!--"})

    assert "</script>" not in encoded and "<!--" not in encoded
    assert json.loads(encoded) == {"text": "</script><script>alert(1)</script> & <!--"}


def test_vite_manifest_provides_entry_script_css_and_version(tmp_path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "src/main.jsx": {
                    "file": "assets/main-abc.js",
                    "css": ["assets/main-abc.css"],
                    "imports": ["_shared.js"],
                    "isEntry": True,
                },
                "_shared.js": {"file": "assets/shared-def.js", "css": ["assets/shared.css"]},
            }
        )
    )

    assets = inertia.load_assets(manifest)

    assert assets.script == "/static/build/assets/main-abc.js"
    assert assets.styles == ("/static/build/assets/main-abc.css", "/static/build/assets/shared.css")
    assert assets.preloads == ("/static/build/assets/shared-def.js",)
    assert len(assets.version) == 16


def test_password_toggle_uses_font_awesome_eye_icons() -> None:
    source = _frontend_source("components", "PasswordInput.jsx")

    assert "fa-eye" in source and "fa-eye-slash" in source
    assert "aria-pressed={visible}" in source


def test_sidebar_contains_customer_and_supplier_links() -> None:
    source = _frontend_source("components", "AppLayout.jsx")

    assert "href: '/customers'" in source
    assert "href: '/suppliers'" in source


def test_user_confirmations_use_the_shared_modal_instead_of_browser_dialogs() -> None:
    sources = [path.read_text() for path in FRONTEND.rglob("*.js*")]

    assert any("ConfirmProvider" in source for source in sources)
    for source in sources:
        assert "window.alert(" not in source
        assert "window.confirm(" not in source


def test_versioned_api_exposes_health_and_requires_session_for_business_data(
    monkeypatch,
) -> None:
    async def database_ready() -> bool:
        return True

    monkeypatch.setattr("fincore.presentation.routes.api.database_is_ready", database_ready)
    client = RobynTestClient(app)

    health = client.get("/api/v1/health")
    accounts = client.get("/api/v1/accounts")

    assert health.status_code == 200
    assert health.json() == {"status": "ok", "version": "v1"}
    assert accounts.status_code == 401
    assert accounts.json()["error"]["code"] == "unauthenticated"
