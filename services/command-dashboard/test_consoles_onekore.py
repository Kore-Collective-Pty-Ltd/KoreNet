"""Tests for the OneKore shell console."""

from __future__ import annotations

import ast
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import consoles  # noqa: E402
from consoles import onekore  # noqa: E402
from flask import Flask  # noqa: E402

_ALL_ENV = (
    onekore.TENANT_ENV
    + onekore.CLIENT_ENV
    + onekore.SECRET_ENV
    + onekore.SESSION_ENV
    + ("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "AUTH_ALLOW_ALL_M365_USERS")
)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for name in _ALL_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(
        consoles,
        "_nav",
        [
            ("Command", "OneKore Home", "/onekore"),
            ("Orchestration", "Desk <A>", "/desk-a"),
        ],
    )


def _app():
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    onekore.register(app, page=lambda t, a, b: f"<h1>{t}</h1>{b}")
    return app.test_client()


def _login(client, **extra):
    user = {
        "email": "ann@korenet.cloud",
        "name": "Ann <script>",
        "sub": "oid-1",
        "auth_method": "m365",
        "tenant": "tid-1",
        "roles": ["portal_admin", "m365_user"],
    }
    user.update(extra)
    with client.session_transaction() as s:
        s["user"] = user


def _configure_m365(monkeypatch):
    monkeypatch.setenv("AZURE_TENANT_ID", "tenant-value")
    monkeypatch.setenv("M365_CLIENT_ID", "client-value")
    monkeypatch.setenv("AzureAd__ClientSecret", "secret-value")
    monkeypatch.setenv("AUTH_SESSION_SECRET", "session-value")


def test_aliases_match_korenet_auth():
    import korenet_auth

    with open(korenet_auth.__file__, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    fn = next(
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.FunctionDef) and n.name == "register_auth"
    )
    calls = [
        tuple(a.value for a in n.args)
        for n in ast.walk(fn)
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_env_first"
    ]
    assert calls[:3] == [onekore.TENANT_ENV, onekore.CLIENT_ENV, onekore.SECRET_ENV]


def test_page_requires_session():
    resp = _app().get("/onekore")
    assert resp.status_code == 302
    assert resp.headers["Location"].startswith("/auth/login?next=/onekore")


def test_api_requires_session_and_echoes_correlation():
    resp = _app().get("/api/onekore/shell", headers={"X-Correlation-Id": "corr-12345"})
    assert resp.status_code == 401
    assert resp.get_json()["error"] == "unauthorized"
    assert resp.headers["X-Correlation-Id"] == "corr-12345"


def test_page_lists_consoles_and_identity_escaped():
    client = _app()
    _login(client)
    html = client.get("/onekore").get_data(as_text=True)
    assert '<a class="ok-link" href="/desk-a">Desk &lt;A&gt;</a>' in html
    assert "Orchestration" in html
    assert "Ann &lt;script&gt;" in html and "<script>" not in html
    assert "portal_admin" in html and "m365_user" in html
    assert "/auth/logout" in html


def test_missing_m365_settings_are_activation_required():
    client = _app()
    _login(client, auth_method="korenet_jwt")
    body = client.get("/api/onekore/shell").get_json()
    assert body["m365"]["ready"] is False
    assert body["m365"]["error"] == "activation_required"
    for env, kv in (
        ("AZURE_TENANT_ID", "AZURE-TENANT-ID"),
        ("AZURE_CLIENT_ID", "AZURE-CLIENT-ID"),
        ("AZURE_CLIENT_SECRET", "AZURE-CLIENT-SECRET"),
    ):
        assert env in body["m365"]["detail"] and kv in body["m365"]["detail"]
    statuses = {d["name"]: d["status"] for d in body["activationDependencies"]}
    assert set(statuses.values()) == {"missing"}
    html = client.get("/onekore").get_data(as_text=True)
    assert '<button class="ok-btn" disabled>Sign in with Microsoft 365</button>' in html
    assert "activation_required: missing AZURE_TENANT_ID" in html


def test_configured_m365_never_leaks_values(monkeypatch):
    _configure_m365(monkeypatch)
    client = _app()
    _login(client)
    resp = client.get("/api/onekore/shell")
    raw = resp.get_data(as_text=True)
    body = resp.get_json()
    assert body["m365"]["ready"] is True and "error" not in body["m365"]
    assert body["m365"]["redirectUri"].endswith("/auth/callback")
    assert body["m365"]["signInPath"] == "/auth/login/m365?next=/onekore"
    sources = {d["keyVaultSecret"]: d["source"] for d in body["activationDependencies"]}
    assert sources["AZURE-CLIENT-ID"] == "M365_CLIENT_ID"
    assert sources["AZURE-CLIENT-SECRET"] == "AzureAd__ClientSecret"
    html = client.get("/onekore").get_data(as_text=True)
    for value in ("tenant-value", "client-value", "secret-value", "session-value"):
        assert value not in raw and value not in html
    assert 'href="/auth/login/m365?next=/onekore"' in html
    assert "Switch Microsoft 365 account" in html


def test_ephemeral_session_secret_is_flagged(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "true")
    deps = {d["name"]: d for d in onekore.activation_dependencies()}
    assert deps["Session signing secret"]["status"] == "ephemeral"


def test_registered_in_dashboard(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_SECRET_ALLOW_EPHEMERAL", "true")
    import app as dashboard

    assert "/onekore" in {r.rule for r in dashboard.app.url_map.iter_rules()}
    client = dashboard.app.test_client()
    assert client.get("/onekore").status_code == 302
    _login(client)
    html = client.get("/onekore").get_data(as_text=True)
    assert "Desk &lt;A&gt;" in html
    assert '<a href="/onekore" class="active">OneKore Home</a>' in html
