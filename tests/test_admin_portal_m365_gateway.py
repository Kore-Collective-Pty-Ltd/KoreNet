from __future__ import annotations

import importlib.util
import re
import sys
from html import unescape
from pathlib import Path
from types import ModuleType
from urllib.parse import parse_qs, urlsplit

import pytest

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

    auth_spec = importlib.util.spec_from_file_location(
        "korenet_auth", ADMIN_SERVICE / "korenet_auth.py"
    )
    assert auth_spec and auth_spec.loader
    auth_module = importlib.util.module_from_spec(auth_spec)
    monkeypatch.setitem(sys.modules, "korenet_auth", auth_module)
    auth_spec.loader.exec_module(auth_module)
    spec = importlib.util.spec_from_file_location(
        "admin_portal_spa_gateway_test",
        ADMIN_SERVICE / "spa_gateway.py",
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.app.config.update(TESTING=True)
    return module.app


@pytest.mark.parametrize("preloaded", [False, True])
def test_gateway_loader_restores_auth_module(monkeypatch, preloaded):
    if preloaded:
        monkeypatch.setitem(sys.modules, "korenet_auth", ModuleType("korenet_auth"))
    else:
        monkeypatch.delitem(sys.modules, "korenet_auth", raising=False)
    previous = sys.modules.get("korenet_auth")
    with monkeypatch.context() as isolated:
        load_gateway(isolated)
        assert Path(sys.modules["korenet_auth"].__file__).resolve() == (
            ADMIN_SERVICE / "korenet_auth.py"
        )
    assert sys.modules.get("korenet_auth") is previous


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


@pytest.mark.parametrize("drop_cookie", [False, True])
def test_exact_approval_handoff_survives_m365_roundtrip(
    monkeypatch, tmp_path, drop_cookie
):
    app = load_gateway(monkeypatch)
    auth = sys.modules["korenet_auth"]
    monkeypatch.setattr(auth, "_OAUTH_FLOW_DIR", str(tmp_path))

    # An offline MSAL fixture tests the real Flask navigation and flow store.
    # No token is acquired or external identity/approval is used.
    class FakeMsal:
        def initiate_auth_code_flow(self, **kwargs):
            return {
                "state": "test-state-123",
                "auth_uri": "https://login.microsoftonline.com/fake",
            }

        def acquire_token_by_auth_code_flow(self, flow, args):
            assert "_korenet_ui_next" not in flow
            assert flow["state"] == args["state"]
            assert args["code"] == "fixture-code"
            return {
                "id_token_claims": {
                    "preferred_username": "fixture@example.test",
                    "name": "Fixture User",
                    "oid": "fixture-object",
                }
            }

    monkeypatch.setattr(auth, "_build_msal_app", lambda *args: FakeMsal())
    headers = {
        "Host": "admin.korenet.cloud",
        "X-Forwarded-Proto": "https",
        "Accept": "text/html",
    }
    client = app.test_client()
    target = "/approvals-console?requestId=fixture%26second%3Dnot-another-request"
    redirect_to_login = client.get(target, headers=headers)
    assert redirect_to_login.status_code == 302
    login_url = redirect_to_login.headers["Location"]
    assert parse_qs(urlsplit(login_url).query)["next"] == [target]
    chooser = client.get(login_url, headers=headers)
    assert chooser.status_code == 200
    m365_link = re.search(r'href="(/auth/login/m365[^"]*)"', chooser.text)
    assert m365_link is not None
    m365_url = unescape(m365_link.group(1))
    assert parse_qs(urlsplit(m365_url).query)["next"] == [target]
    login = client.get(m365_url, headers=headers)
    assert login.status_code == 302
    assert login.headers["Location"] == "https://login.microsoftonline.com/fake"

    # Cookie-less browsers recover the exact target from the server-side state.
    callback_client = app.test_client() if drop_cookie else client
    response = callback_client.get(
        "/auth/callback?state=test-state-123&code=fixture-code", headers=headers
    )
    assert response.status_code == 302
    assert response.headers["Location"] == target
    assert parse_qs(urlsplit(response.headers["Location"]).query) == {
        "requestId": ["fixture&second=not-another-request"]
    }


def test_recovered_oauth_flow_rejects_external_target(monkeypatch, tmp_path):
    app = load_gateway(monkeypatch)
    auth = sys.modules["korenet_auth"]
    monkeypatch.setattr(auth, "_OAUTH_FLOW_DIR", str(tmp_path))

    class FakeMsal:
        def acquire_token_by_auth_code_flow(self, flow, args):
            assert "_korenet_ui_next" not in flow
            return {
                "id_token_claims": {
                    "preferred_username": "fixture@example.test",
                    "oid": "fixture-object",
                }
            }

    monkeypatch.setattr(auth, "_build_msal_app", lambda *args: FakeMsal())
    auth._store_oauth_flow(
        "test-state-456",
        {"state": "test-state-456", "_korenet_ui_next": "//elsewhere.example"},
    )
    response = app.test_client().get(
        "/auth/callback?state=test-state-456&code=fixture-code",
        headers={"Host": "admin.korenet.cloud", "X-Forwarded-Proto": "https"},
    )
    assert response.status_code == 302
    assert response.headers["Location"] == "/"
