"""Guard the Benjii Search asset aliases in the shared UX layer.

`services/crm-portal/app.py` puts `services/shared` ahead of the service
directory on `sys.path`, so the shared module is the one that actually loads at
runtime. Aliases present only in the service-local copy are dead code.
"""

from __future__ import annotations

import importlib.util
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
    shared_aliases = {rule for rule in ALIAS_RULES if rule in SHARED_UX.read_text(encoding="utf-8")}
    crm_aliases = {rule for rule in ALIAS_RULES if rule in CRM_UX.read_text(encoding="utf-8")}
    assert shared_aliases == crm_aliases == ALIAS_RULES


def test_ux_registration_failure_is_logged_not_swallowed() -> None:
    lines = CRM_APP.read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if "register_ux(app" in line)
    handler = "\n".join(lines[start : start + 8])
    assert "log.exception" in handler
    assert "except Exception:\n    pass" not in handler
