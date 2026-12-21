"""Tests for the M365 (Entra) sign-in module.

Covers the pure logic — env resolution, UPN -> session mapping, tenant map
parsing, next-URL safety — without contacting Microsoft. The HTTP routes are
exercised for the not-configured fail-closed path via the app client fixture.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import m365_auth  # noqa: E402


def _clear_m365_env(monkeypatch):
    for name in (
        "AZURE_TENANT_ID", "AzureAd__TenantId", "MicrosoftGraph__TenantId",
        "GRAPH_TENANT_ID", "M365_TENANT_ID",
        "AZURE_CLIENT_ID", "AzureAd__ClientId", "MicrosoftGraph__ClientId",
        "GRAPH_CLIENT_ID", "M365_CLIENT_ID",
        "AZURE_CLIENT_SECRET", "AzureAd__ClientSecret",
        "MicrosoftGraph__ClientSecret", "GRAPH_CLIENT_SECRET",
        "M365_CLIENT_SECRET", "AZURE_FEDERATED_TOKEN_FILE",
        "KORENET_PORTAL_M365_TENANT_MAP",
    ):
        monkeypatch.delenv(name, raising=False)


def test_is_configured_false_without_env(monkeypatch):
    _clear_m365_env(monkeypatch)
    assert not m365_auth.is_configured()


def test_is_configured_true_with_env(monkeypatch):
    _clear_m365_env(monkeypatch)
    monkeypatch.setenv("AZURE_TENANT_ID", "tid")
    monkeypatch.setenv("AZURE_CLIENT_ID", "cid")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "sec")
    assert m365_auth.is_configured()


def test_signin_client_id_prefers_azure(monkeypatch):
    _clear_m365_env(monkeypatch)
    monkeypatch.setenv("AZURE_CLIENT_ID", "app-reg")
    monkeypatch.setenv("M365_CLIENT_ID", "explicit")
    assert m365_auth._signin_client_id() == "app-reg"


def test_signin_client_id_demotes_azure_under_workload_identity(monkeypatch):
    _clear_m365_env(monkeypatch)
    # WI webhook injects the managed identity into AZURE_CLIENT_ID; the real
    # sign-in app registration must win or login fails AADSTS650051.
    monkeypatch.setenv("AZURE_FEDERATED_TOKEN_FILE", "/var/run/token")
    monkeypatch.setenv("AZURE_CLIENT_ID", "managed-identity")
    monkeypatch.setenv("M365_CLIENT_ID", "app-reg")
    assert m365_auth._signin_client_id() == "app-reg"


def test_tenant_map_json(monkeypatch):
    monkeypatch.setenv(
        "KORENET_PORTAL_M365_TENANT_MAP",
        '{"Ops@ABSA.example": "absa", "ops@fnb.example": "fnb"}',
    )
    assert m365_auth._m365_tenant_map() == {
        "ops@absa.example": "absa",
        "ops@fnb.example": "fnb",
    }


def test_tenant_map_pairs(monkeypatch):
    monkeypatch.setenv(
        "KORENET_PORTAL_M365_TENANT_MAP",
        "ops@absa.example=absa;ops@fnb.example=fnb",
    )
    assert m365_auth._m365_tenant_map()["ops@absa.example"] == "absa"


def test_tenant_map_empty(monkeypatch):
    monkeypatch.delenv("KORENET_PORTAL_M365_TENANT_MAP", raising=False)
    assert m365_auth._m365_tenant_map() == {}


def test_operator_session_named_operator(monkeypatch):
    session = m365_auth._operator_session_for("Bryan@KoreNet.Cloud", "Bryan M")
    assert session is not None
    assert session["operator_email"] == "bryan@korenet.cloud"
    assert session["operator_display"] == "Bryan Maiden"
    assert session["deals_scope"] == "fnb,standardbank,abn-amro"
    assert session["auth_method"] == "m365"


def test_operator_session_fleet_domain_fallback():
    session = m365_auth._operator_session_for("jane.doe@korenet.cloud", "")
    assert session is not None
    assert session["operator_email"] == "jane.doe@korenet.cloud"
    assert session["operator_display"] == "Jane Doe"
    assert session["deals_scope"] == ""


def test_operator_session_rejects_foreign_domain():
    assert m365_auth._operator_session_for("attacker@evil.example", "") is None


def test_tenant_session_requires_mapping(monkeypatch):
    tenants = {"absa": object()}
    monkeypatch.delenv("KORENET_PORTAL_M365_TENANT_MAP", raising=False)
    assert m365_auth._tenant_session_for("ops@absa.example", tenants) is None
    monkeypatch.setenv(
        "KORENET_PORTAL_M365_TENANT_MAP", '{"ops@absa.example": "absa"}'
    )
    session = m365_auth._tenant_session_for("Ops@Absa.Example", tenants)
    assert session == {
        "tenant_id": "absa",
        "auth_method": "m365",
        "m365_upn": "Ops@Absa.Example",
    }
    # Mapped UPN but unknown tenant id still fails closed.
    monkeypatch.setenv(
        "KORENET_PORTAL_M365_TENANT_MAP", '{"ops@absa.example": "ghost"}'
    )
    assert m365_auth._tenant_session_for("ops@absa.example", tenants) is None


def test_tenant_session_for_request_fleet_host_resolution(monkeypatch):
    """Fleet staff take the tenant of the host they signed in on."""
    tenants = {"absa": object(), "vector-zulu": object()}
    monkeypatch.delenv("KORENET_PORTAL_M365_TENANT_MAP", raising=False)
    resolve = lambda host: "absa" if host == "absa.korenet.cloud" else "vector-zulu"

    # Fleet UPN on a tenant host gets that tenant.
    session = m365_auth._tenant_session_for_request(
        "bryan@korenet.cloud", "absa.korenet.cloud", tenants, resolve
    )
    assert session["tenant_id"] == "absa"
    assert session["auth_method"] == "m365"
    assert session["m365_upn"] == "bryan@korenet.cloud"

    # Non-fleet UPN with no map entry still fails closed.
    assert (
        m365_auth._tenant_session_for_request(
            "ops@absa.example", "absa.korenet.cloud", tenants, resolve
        )
        is None
    )

    # No resolver -> fail closed even for fleet UPNs.
    assert (
        m365_auth._tenant_session_for_request(
            "bryan@korenet.cloud", "absa.korenet.cloud", tenants, None
        )
        is None
    )

    # Explicit map entry wins over host resolution.
    monkeypatch.setenv(
        "KORENET_PORTAL_M365_TENANT_MAP", '{"bryan@korenet.cloud": "vector-zulu"}'
    )
    session = m365_auth._tenant_session_for_request(
        "bryan@korenet.cloud", "absa.korenet.cloud", tenants, resolve
    )
    assert session["tenant_id"] == "vector-zulu"


def test_safe_next_rejects_external():
    assert m365_auth._safe_next("https://evil.example/x") == ""
    assert m365_auth._safe_next("//evil.example/x") == ""
    assert m365_auth._safe_next("deals") == ""
    assert m365_auth._safe_next("") == ""
    assert m365_auth._safe_next("/deals") == "/deals"


def test_signin_m365_fails_closed_when_unconfigured(app_client, monkeypatch):
    _clear_m365_env(monkeypatch)
    resp = app_client.get("/signin/m365", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"].startswith("/signin?error=")


def test_callback_without_flow_fails_closed(app_client):
    resp = app_client.get(
        "/signin/m365/callback?state=nonexistent", follow_redirects=False
    )
    assert resp.status_code == 303
    assert "OAuth%20session%20expired" in resp.headers["location"]


def test_callback_error_passthrough(app_client):
    resp = app_client.get(
        "/signin/m365/callback?error=access_denied&error_description=nope",
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert resp.headers["location"].startswith("/signin?error=")


def test_finalize_with_bad_ticket_fails_closed(app_client):
    resp = app_client.get("/signin/m365/finalize?t=bogus", follow_redirects=False)
    assert resp.status_code == 303
    assert "expired" in resp.headers["location"]
