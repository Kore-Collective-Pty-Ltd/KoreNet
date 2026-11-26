"""Tests for the Admin / SuperAdmin console."""

from __future__ import annotations

import base64
import json
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(__file__))

from consoles import admin_console as ac  # noqa: E402
from flask import Flask  # noqa: E402

_ENV = (
    "KORENET_API_URL",
    "KORENET_BEARER_TOKEN",
    "LICK__HmacKey",
    "UNIVERSAL_LICK_HMAC_KEY",
    "KORE_LICK_HMAC_KEY",
    "LICK_HMAC_KEY",
    "LICK__SIGNER",
    "SERVICE_NAME",
    ac.RBAC_ACTION_ENV,
    "AUTH_SUPERADMIN_EMAILS",
    "AUTH_SUPERADMIN_EXTRA_EMAILS",
)


class _Resp:
    def __init__(self, status=200, body=b"{}"):
        self.status_code = status
        self.content = body
        self.headers = {}


class _Http:
    def __init__(self, resp=None, exc=None):
        self.calls = []
        self.resp = resp or _Resp()
        self.exc = exc

    def request(self, method, url, data=None, headers=None, timeout=None):
        self.calls.append({"method": method, "url": url, "headers": headers})
        if self.exc:
            raise self.exc
        return self.resp


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in _ENV:
        monkeypatch.delenv(name, raising=False)


def _configure(monkeypatch):
    monkeypatch.setenv("KORENET_API_URL", "http://api:8080/api/v1")
    monkeypatch.setenv("KORENET_BEARER_TOKEN", "tok")
    monkeypatch.setenv("LICK__HmacKey", base64.b64encode(b"lick-key").decode())


def _client(http=None):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    ac.register(app, page=lambda t, a, b: f"<h1>{t}</h1>{b}", http=http or _Http())
    return app.test_client()


def _login(client, roles=("admin",)):
    with client.session_transaction() as s:
        s["user"] = {
            "email": "ann@korenet.cloud",
            "name": "Ann",
            "roles": list(roles),
            "auth_method": "m365",
        }


API_ROUTES = (
    "/api/admin-console/me",
    "/api/admin-console/sessions",
    "/api/admin-console/auth-model",
    "/api/admin-console/config-posture",
    "/api/admin-console/rbac-proposal",
    "/api/admin-console/upstream/users",
)


def test_nav_entry():
    assert ac.NAV == [("Administration", "Admin Console", "/admin-console")]


@pytest.mark.parametrize("path", API_ROUTES + ("/admin-console",))
def test_requires_session(path):
    assert _client().get(path).status_code == 401


@pytest.mark.parametrize("roles", [(), ("portal_admin",), ("m365_user", "ops")])
@pytest.mark.parametrize("path", API_ROUTES + ("/admin-console",))
def test_non_admin_roles_are_forbidden(path, roles):
    http = _Http()
    client = _client(http)
    _login(client, roles)
    assert client.get(path).status_code == 403
    assert http.calls == []


@pytest.mark.parametrize("role", ["admin", "superadmin"])
def test_admin_and_superadmin_can_open_page(role):
    client = _client()
    _login(client, (role,))
    r = client.get("/admin-console")
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "Admin Console" in html
    assert "/api/workflow-fabric/runs" in html
    assert "Idempotency-Key" in html


def test_me_reports_session_identity_with_correlation():
    client = _client()
    _login(client, ("superadmin", "admin"))
    r = client.get(
        "/api/admin-console/me", headers={"X-Correlation-Id": "corr-12345678"}
    )
    body = r.get_json()
    assert r.status_code == 200
    assert body["email"] == "ann@korenet.cloud"
    assert body["roles"] == ["admin", "superadmin"]
    assert body["correlationId"] == "corr-12345678"
    assert r.headers["X-Correlation-Id"] == "corr-12345678"


def test_sessions_reports_missing_session_store():
    client = _client()
    _login(client)
    r = client.get("/api/admin-console/sessions")
    assert r.status_code == 503
    assert r.get_json()["error"] == "activation_required"


def test_auth_model_uses_korenet_auth_sources(monkeypatch):
    monkeypatch.setenv("AUTH_SUPERADMIN_EMAILS", "Boss@KoreNet.cloud, ")
    client = _client()
    _login(client)
    body = client.get("/api/admin-console/auth-model").get_json()
    assert body["superadminRoles"] == ["admin", "superadmin", "portal_admin"]
    assert body["portalRoles"] == ["portal_admin"]
    assert body["superadminEmails"] == ["boss@korenet.cloud"]


def test_config_posture_reports_presence_never_values(monkeypatch):
    monkeypatch.setenv("KORENET_BEARER_TOKEN", "super-secret-token-value")
    monkeypatch.setenv("BLOCKCHAIN_MODE", "PRODUCTION")
    client = _client()
    _login(client)
    r = client.get("/api/admin-console/config-posture")
    text = r.get_data(as_text=True)
    assert "super-secret-token-value" not in text
    items = {i["area"]: i for i in r.get_json()["items"]}
    assert items["KoreNet.API bearer"]["status"] == "configured"
    assert items["KoreNet.API bearer"]["configuredBy"] == "KORENET_BEARER_TOKEN"
    assert items["Workflow Fabric LICK key"]["status"] in {"configured", "missing"}
    flags = {f["name"]: f for f in r.get_json()["processFlags"]}
    assert flags["BLOCKCHAIN_MODE"]["value"] == "PRODUCTION"


def test_upstream_activation_required_names_missing_config():
    http = _Http()
    client = _client(http)
    _login(client)
    r = client.get("/api/admin-console/upstream/users")
    body = r.get_json()
    assert r.status_code == 503
    assert body["error"] == "activation_required"
    assert "KORENET_API_URL" in body["missing"]
    assert "KORENET_BEARER_TOKEN" in body["missing"]
    assert any("LICK__HmacKey" in m for m in body["missing"])
    assert http.calls == []


def test_upstream_rejects_paths_outside_allow_list(monkeypatch):
    _configure(monkeypatch)
    http = _Http()
    client = _client(http)
    _login(client)
    for name in ("../users", "admin/users", "users/1", "transfers"):
        assert client.get(f"/api/admin-console/upstream/{name}").status_code == 404
    assert client.post("/api/admin-console/upstream/users").status_code == 405
    assert http.calls == []


def test_upstream_signs_and_forwards(monkeypatch):
    _configure(monkeypatch)
    http = _Http(_Resp(200, b'{"users":[]}'))
    client = _client(http)
    _login(client, ("superadmin",))
    r = client.get(
        "/api/admin-console/upstream/users",
        headers={"X-Correlation-Id": "corr-abcdef12"},
    )
    assert r.status_code == 200
    assert r.get_json() == {"users": []}
    assert r.headers["X-Correlation-Id"] == "corr-abcdef12"
    call = http.calls[0]
    h = call["headers"]
    assert call["method"] == "GET"
    assert call["url"] == "http://api:8080/api/v1/admin/users"
    assert h["Authorization"] == "Bearer tok"
    assert h["X-Correlation-Id"] == "corr-abcdef12"
    assert {"x-lick-ts", "x-lick-sig"} <= set(h)
    actor = json.loads(base64.urlsafe_b64decode(h["X-Kore-Actor"] + "=="))
    assert actor["sub"] == "ann@korenet.cloud"
    assert actor["roles"] == ["superadmin"]
    expected = ac.sign_kore_lick(
        b"lick-key",
        "GET",
        "/api/v1/admin/users",
        h["X-Kore-LICK-Timestamp"],
        h["X-Kore-LICK-Nonce"],
        b"",
        h["X-Kore-Actor"],
    )
    assert h["X-Kore-LICK-Signature"] == expected


def test_upstream_unreachable_returns_502(monkeypatch):
    _configure(monkeypatch)
    client = _client(_Http(exc=requests.ConnectionError("down")))
    _login(client)
    r = client.get("/api/admin-console/upstream/feature-flags")
    assert r.status_code == 502
    assert r.get_json()["error"] == "upstream_unreachable"


def test_upstream_passes_through_upstream_status(monkeypatch):
    _configure(monkeypatch)
    client = _client(_Http(_Resp(401, b'{"error":"unauthorized"}')))
    _login(client)
    assert client.get("/api/admin-console/upstream/security-rights").status_code == 401


def test_rbac_proposal_disabled_without_governed_action():
    client = _client()
    _login(client)
    body = client.get("/api/admin-console/rbac-proposal").get_json()
    assert body["enabled"] is False
    assert ac.RBAC_ACTION_ENV in body["reason"]


def test_rbac_proposal_rejects_invalid_action_key(monkeypatch):
    monkeypatch.setenv(ac.RBAC_ACTION_ENV, "../runs")
    client = _client()
    _login(client)
    assert client.get("/api/admin-console/rbac-proposal").get_json()["enabled"] is False


def test_rbac_proposal_enabled_when_action_configured(monkeypatch):
    monkeypatch.setenv(ac.RBAC_ACTION_ENV, "access.role.change")
    client = _client()
    _login(client)
    body = client.get("/api/admin-console/rbac-proposal").get_json()
    assert body == {**body, "enabled": True, "actionKey": "access.role.change"}


def test_module_has_no_state_changing_routes():
    app = Flask(__name__)
    ac.register(app, page=lambda t, a, b: b, http=_Http())
    for rule in app.url_map.iter_rules():
        if rule.endpoint.startswith("admin_console"):
            assert rule.methods - {"GET", "HEAD", "OPTIONS"} == set()
