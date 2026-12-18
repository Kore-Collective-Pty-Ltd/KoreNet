"""Guard the Benjii Search asset aliases in the shared UX layer.

`services/crm-portal/app.py` puts `services/shared` ahead of the service
directory on `sys.path`, so the shared module is the one that actually loads at
runtime. Aliases present only in the service-local copy are dead code.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SHARED_UX = REPO_ROOT / "services" / "shared" / "ux_enhancements.py"
CRM_UX = REPO_ROOT / "services" / "crm-portal" / "ux_enhancements.py"
CRM_APP = REPO_ROOT / "services" / "crm-portal" / "app.py"

ALIAS_RULES = {
    "/benjii-search/widget.css",
    "/benjii-search/widget.js",
    "/benjii-search/api/query",
}


def _load(path: Path, name: str):
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_shared_module_exists() -> None:
    assert SHARED_UX.is_file()


def test_shared_register_ux_binds_benjii_search_aliases() -> None:
    flask = pytest.importorskip("flask")
    module = _load(SHARED_UX, "shared_ux_enhancements")
    app = flask.Flask(__name__)
    module.register_ux(app, service_name="Test Portal")
    rules = {str(rule) for rule in app.url_map.iter_rules()}
    assert ALIAS_RULES <= rules


def test_shared_assets_serve_real_mimetypes() -> None:
    flask = pytest.importorskip("flask")
    module = _load(SHARED_UX, "shared_ux_enhancements_mime")
    app = flask.Flask(__name__)
    module.register_ux(app, service_name="Test Portal")
    client = app.test_client()

    css = client.get("/benjii-search/widget.css")
    assert css.status_code == 200
    assert css.mimetype == "text/css"

    js = client.get("/benjii-search/widget.js")
    assert js.status_code == 200
    assert js.mimetype == "application/javascript"


def test_service_local_copy_does_not_drift_from_shared() -> None:
    shared_aliases = {
        rule for rule in ALIAS_RULES if rule in SHARED_UX.read_text(encoding="utf-8")
    }
    crm_aliases = {
        rule for rule in ALIAS_RULES if rule in CRM_UX.read_text(encoding="utf-8")
    }
    assert shared_aliases == crm_aliases == ALIAS_RULES


def test_ux_registration_failure_is_logged_not_swallowed() -> None:
    lines = CRM_APP.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if "register_ux(app" in line)
    handler = "\n".join(lines[start : start + 8])
    assert "log.exception" in handler
    assert "except Exception:\n    pass" not in handler


@pytest.mark.parametrize("bar_first", [False, True])
def test_benjii_bar_assets_and_post_survive_ux_registration_order(
    monkeypatch, tmp_path, bar_first
):
    flask = pytest.importorskip("flask")
    ux = _load(SHARED_UX, "shared_ux_search_collision")
    bar = _load(
        REPO_ROOT / "services/shared/benjii_search_bar.py",
        "shared_benjii_search_collision",
    )
    app = flask.Flask(__name__)
    if bar_first:
        bar.register(app)
    ux.register_ux(app, data_dir=str(tmp_path), enable_benjii_search=False)
    if not bar_first:
        bar.register(app)
    monkeypatch.setattr(
        bar, "_post", lambda *args: {"ok": True, "data": {"answer": "Search response"}}
    )
    client = app.test_client()
    js = client.get("/benjii-search/widget.js")
    assert js.mimetype == "application/javascript"
    assert "kn-benjii-bar" in js.get_data(as_text=True)
    css = client.get("/benjii-search/widget.css")
    assert "#kn-benjii-bar" in css.get_data(as_text=True)
    response = client.post("/benjii-search/api/query", json={"q": "find the service"})
    assert response.status_code == 200
    assert response.json["answer"] == "Search response"


def test_palette_bounds_provider_limit_and_surfaces_provider_failure(tmp_path):
    flask = pytest.importorskip("flask")
    module = _load(SHARED_UX, "shared_ux_search_errors")
    received = []

    def provider(query, limit):
        received.append(limit)
        if query == "broken":
            raise RuntimeError("provider unavailable")
        return [{"title": "Result", "href": "/result"}]

    app = flask.Flask(__name__)
    module.register_ux(app, data_dir=str(tmp_path), search_provider=provider)
    client = app.test_client()
    assert client.get("/api/portal/search?q=result&limit=-5").json["results"]
    assert received[-1] == 1
    assert client.get("/api/portal/search?q=result&limit=10000").json["results"]
    assert received[-1] == 50
    failed = client.get("/api/portal/search?q=broken")
    assert failed.status_code == 503
    assert failed.json["error"] == "search_unavailable"


def test_palette_and_bar_keyboard_ownership_and_result_reset():
    module = _load(SHARED_UX, "shared_ux_search_keyboard")
    bar = _load(
        REPO_ROOT / "services/shared/benjii_search_bar.py", "shared_benjii_keyboard"
    )
    assert "pal.ai=-1;pal.flat=[];" in module._JS
    assert "version!==searchVersion" in module._JS
    assert "if(window.__koreUxLoaded)return;" in module._JS
    assert "if (document.querySelector('.kux-palette')) return;" in bar._widget_js(
        "KoreNet", "test"
    )


def test_top_bar_mounts_inside_main_column_not_body_flex_item():
    """The bar must mount inside the page's main content column.

    Sidebar layouts set ``body{display:flex}`` — a bar inserted as a direct
    ``<body>`` child collapses into a vertical strip on the left instead of a
    top search bar (observed on crm.korenet.cloud).
    """
    bar = _load(
        REPO_ROOT / "services/shared/benjii_search_bar.py", "shared_benjii_mount"
    )
    js = bar._widget_js("KoreNet", "test")
    assert 'document.querySelector(\'main,[role="main"],#main' in js
    assert "host.insertBefore(bar, host.firstChild)" in js
    # Direct-body insertion is only the last-resort fallback.
    assert "else document.body.insertBefore(bar, document.body.firstChild)" in js


def test_shared_registration_installs_top_bar_once_and_keeps_palette(tmp_path):
    flask = pytest.importorskip("flask")
    ux = _load(SHARED_UX, "shared_ux_auto_bar")
    app = flask.Flask(__name__)
    app.add_url_rule(
        "/",
        view_func=lambda: "<html><body><nav><a href='/records'>Records</a></nav></body></html>",
    )
    ux.register_ux(app, data_dir=str(tmp_path))
    ux.register_ux(app, data_dir=str(tmp_path))
    client = app.test_client()
    html = client.get("/").get_data(as_text=True)
    assert html.count("/benjii-search/widget.js") == 1
    assert html.count('src="/static/kore-ux.js"') == 1
    assert "kn-benjii-bar" in client.get("/benjii-search/widget.js").get_data(
        as_text=True
    )
    assert "kux-palette" in client.get("/static/kore-ux.js").get_data(as_text=True)


def test_top_bar_uses_canonical_authenticated_chat_contract(monkeypatch, tmp_path):
    flask = pytest.importorskip("flask")
    ux = _load(SHARED_UX, "shared_ux_chat_contract")
    app = flask.Flask(__name__)
    ux.register_ux(app, data_dir=str(tmp_path))
    bar = app.extensions["kore_ux_benjii_search"]
    calls = []

    def post(url, payload, correlation):
        calls.append((url, payload, correlation))
        return {"ok": True, "data": {"reply": "Answer"}}

    monkeypatch.setattr(bar, "_post", post)
    response = app.test_client().post(
        "/benjii-search/api/query",
        json={"q": "Find my report"},
        headers={"X-Correlation-ID": "search-test"},
    )
    assert response.status_code == 200
    assert response.json["answer"] == "Answer"
    assert calls[0][0].endswith("/api/v1/agent/chat")
    assert calls[0][1]["agentId"] == "benjii-prime"
    assert calls[0][1]["message"] == "Find my report"
    assert calls[0][1]["correlationId"] == "search-test"
    monkeypatch.setattr(bar, "_post", lambda *args: {"ok": True, "data": []})
    assert (
        app.test_client()
        .post("/benjii-search/api/query", json={"q": "test"})
        .status_code
        == 502
    )
    assert (
        app.test_client().post("/benjii-search/api/query", json={"q": 4}).status_code
        == 400
    )
