from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
ADMIN_SERVICE = REPO_ROOT / "services" / "admin-portal"


def load_gateway(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_SECRET", "local-test-session-key-32-bytes-minimum")
    monkeypatch.setenv("KORENET_JWT_SECRET", "local-test-jwt-key-32-bytes-minimum")
    monkeypatch.setenv("AZURE_TENANT_ID", "c44685be-fd01-4433-a3b6-c46d3e11b82c")
    monkeypatch.setenv("AZURE_CLIENT_ID", "806affba-91cf-427b-b5bd-2442e24b4961")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "non-secret-local-route-test")
    monkeypatch.setenv("ADMIN_STATIC_ROOT", str(REPO_ROOT / "AdminPortal" / "dist"))
    monkeypatch.syspath_prepend(str(ADMIN_SERVICE))

    sys.modules.pop("korenet_auth", None)
    spec = importlib.util.spec_from_file_location(
        "admin_portal_spa_gateway_test",
        ADMIN_SERVICE / "spa_gateway.py",
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.app.config.update(TESTING=True)
    return module.app


def test_auth_session_is_json_not_spa(monkeypatch):
    app = load_gateway(monkeypatch)
    response = app.test_client().get(
        "/auth/session",
        headers={"Host": "approvals.korenet.cloud", "X-Forwarded-Proto": "https"},
    )

    assert response.status_code == 401
    assert response.is_json
    assert response.get_json() == {"authenticated": False}


def test_m365_login_uses_approvals_callback(monkeypatch):
    app = load_gateway(monkeypatch)
    response = app.test_client().get(
        "/auth/login/m365",
        headers={"Host": "approvals.korenet.cloud", "X-Forwarded-Proto": "https"},
        follow_redirects=False,
    )

    assert response.status_code == 302
    location = response.headers["Location"]
    assert location.startswith("https://login.microsoftonline.com/")
    assert (
        "redirect_uri=https%3A%2F%2Fapprovals.korenet.cloud%2Fauth%2Fcallback"
        in location
    )
