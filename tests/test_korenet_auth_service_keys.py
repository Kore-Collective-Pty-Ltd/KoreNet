"""Service-key auth: X-API-Key and multi-env CRM keys."""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

_SHARED_AUTH = (
    Path(__file__).resolve().parents[1] / "services" / "shared" / "korenet_auth.py"
)


def _load_shared_auth():
    spec = importlib.util.spec_from_file_location("korenet_auth_shared", _SHARED_AUTH)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def auth_module(monkeypatch):
    for name in (
        "KORENET_SERVICE_SECRET",
        "CRM_API_KEY",
        "CRM_SERVICE_SECRET",
        "PAYROLL_CRM_API_KEY",
        "CRM_SERVICE_API_KEYS",
    ):
        monkeypatch.delenv(name, raising=False)
    return _load_shared_auth()


def test_validate_accepts_crm_api_key_env(auth_module, monkeypatch):
    monkeypatch.setenv("CRM_API_KEY", "test-crm-api-key-12345")
    assert auth_module._validate_service_key("test-crm-api-key-12345") is True
    assert auth_module._validate_service_key("wrong-key") is False


def test_validate_any_configured_key(auth_module, monkeypatch):
    monkeypatch.setenv("KORENET_SERVICE_SECRET", "primary-secret")
    monkeypatch.setenv("CRM_API_KEY", "crm-only-key")
    keys = auth_module._configured_service_keys()
    assert "primary-secret" in keys
    assert "crm-only-key" in keys
    assert auth_module._validate_service_key("crm-only-key") is True


def test_flask_enforce_auth_accepts_x_api_key_header(auth_module, monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret-for-flask")
    monkeypatch.setenv("CRM_API_KEY", "header-test-key")
    monkeypatch.setenv("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "true")

    from flask import Flask

    app = Flask(__name__)
    auth_module.register_auth(app, service_name="test")

    @app.route("/api/payroll/EMP-001/full-profile")
    def profile():
        return {"ok": True}

    client = app.test_client()
    bad = client.get(
        "/api/payroll/EMP-001/full-profile",
        headers={"X-API-Key": "wrong", "Accept": "application/json"},
    )
    assert bad.status_code == 401

    good = client.get(
        "/api/payroll/EMP-001/full-profile",
        headers={"X-API-Key": "header-test-key", "Accept": "application/json"},
    )
    assert good.status_code == 200
    assert good.get_json() == {"ok": True}


def test_ingress_validation_requires_authenticated_session(auth_module, monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_SECRET", "isolated-ingress-test-session-key")
    from flask import Flask

    app = Flask(__name__)
    auth_module.register_auth(app, service_name="ingress-test")
    client = app.test_client()
    anonymous = client.get("/auth/ingress", headers={"Accept": "text/html"})
    assert anonymous.status_code == 401
    assert "Location" not in anonymous.headers
    assert anonymous.headers["Cache-Control"] == "no-store"
    forged = client.get(
        "/auth/ingress",
        headers={
            "X-Auth-Request-User": "fake-user",
            "Cookie": "session=invalid",
            "X-SSL-Client-Verify": "SUCCESS",
            "X-SSL-Client-DN": "CN=superadmin,OU=superadmin,O=KoreNet",
        },
    )
    assert forged.status_code == 401
    with client.session_transaction() as session:
        session["user"] = {"sub": "test-user", "auth_method": "m365"}
    authenticated = client.get("/auth/ingress")
    assert authenticated.status_code == 204
    assert authenticated.data == b""
    assert authenticated.headers["Cache-Control"] == "no-store"


def test_ingress_validation_keeps_bearer_and_service_key_support(
    auth_module, monkeypatch
):
    monkeypatch.setenv("AUTH_SESSION_SECRET", "isolated-ingress-test-session-key")
    monkeypatch.setenv("CRM_API_KEY", "isolated-ingress-service-key")
    from flask import Flask

    app = Flask(__name__)
    auth_module.register_auth(app, service_name="ingress-test")
    client = app.test_client()
    assert (
        client.get(
            "/auth/ingress", headers={"Authorization": "Bearer invalid"}
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/auth/ingress", headers={"X-API-Key": "isolated-ingress-service-key"}
        ).status_code
        == 204
    )


@pytest.mark.parametrize(
    "host",
    (
        "crypto.korenet.cloud",
        "cryptohost.korenet.cloud",
        "cryptohostservice.korenet.cloud",
    ),
)
def test_m365_callback_session_is_accepted_by_ingress(auth_module, monkeypatch, host):
    monkeypatch.setenv("AUTH_SESSION_SECRET", "isolated-ingress-test-session-key")
    monkeypatch.setenv("AZURE_TENANT_ID", "test-tenant")
    monkeypatch.setenv("M365_CLIENT_ID", "test-client")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "test-only-not-a-real-credential")
    monkeypatch.setattr(auth_module, "_store_oauth_flow", lambda *args: None)
    tickets = {}
    monkeypatch.setattr(
        auth_module,
        "_store_login_ticket",
        lambda ticket, identity: tickets.update({ticket: identity}),
    )
    monkeypatch.setattr(
        auth_module, "_load_login_ticket", lambda ticket: tickets.pop(ticket, None)
    )
    callbacks = []

    class FakeMsal:
        def initiate_auth_code_flow(self, **kwargs):
            callbacks.append(kwargs["redirect_uri"])
            return {
                "state": "synthetic-state",
                "auth_uri": "https://login.microsoftonline.com/test-tenant/oauth2/v2.0/authorize",
            }

        def acquire_token_by_auth_code_flow(self, flow, arguments):
            if arguments["state"] != flow["state"]:
                raise ValueError("Invalid state")
            return {
                "id_token_claims": {
                    "oid": "test-user",
                    "tid": "test-tenant",
                    "preferred_username": "reader@example.test",
                }
            }

    monkeypatch.setattr(auth_module, "_build_msal_app", lambda *args: FakeMsal())
    from flask import Flask

    app = Flask(__name__)
    auth_module.register_auth(app, service_name="ingress-test")
    client = app.test_client()
    base = f"https://{host}"
    login = client.get("/auth/login/m365?next=/", base_url=base)
    assert login.status_code == 302
    assert login.headers["Location"].startswith("https://login.microsoftonline.com/")
    assert callbacks == [base + "/auth/callback"]
    rejected = client.get("/auth/callback?state=invalid&code=fake", base_url=base)
    assert rejected.status_code == 302
    assert client.get("/auth/ingress", base_url=base).status_code == 401
    client.get("/auth/login/m365?next=/", base_url=base)
    callback = client.get(
        "/auth/callback?state=synthetic-state&code=fake", base_url=base
    )
    assert callback.status_code == 200
    assert len(tickets) == 1
    ticket = next(iter(tickets))
    finalized = client.get(f"/auth/finalize?t={ticket}&next=/", base_url=base)
    assert finalized.status_code == 302
    assert finalized.headers["Location"] == "/"
    assert client.get("/auth/ingress", base_url=base).status_code == 204
    with client.session_transaction(base_url=base) as session:
        session.clear()
    client.get(f"/auth/finalize?t={ticket}&next=/", base_url=base)
    assert client.get("/auth/ingress", base_url=base).status_code == 401
