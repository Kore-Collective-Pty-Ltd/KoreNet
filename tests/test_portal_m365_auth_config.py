from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from flask import Flask

REPO_ROOT = Path(__file__).resolve().parents[1]


_AUTH_MODULES = [
    (
        "crm_portal_auth_config",
        REPO_ROOT / "services" / "crm-portal" / "korenet_auth.py",
    ),
    (
        "ncd_portal_auth_config",
        REPO_ROOT / "services" / "ncd-portal" / "korenet_auth.py",
    ),
]


def _load_auth_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(("module_name", "module_path"), _AUTH_MODULES)
def test_portal_auth_defaults_to_all_m365_users(monkeypatch, module_name, module_path):
    for env_name in (
        "AZURE_TENANT_ID",
        "AZURE_CLIENT_ID",
        "AZURE_CLIENT_SECRET",
        "AUTH_ALLOW_ALL_M365_USERS",
    ):
        monkeypatch.delenv(env_name, raising=False)
    monkeypatch.setenv("AzureAd__TenantId", "tenant-from-azuread")
    monkeypatch.setenv("MicrosoftGraph__ClientId", "client-from-graph")
    monkeypatch.setenv("MicrosoftGraph__ClientSecret", "secret-from-graph")
    monkeypatch.setenv("AUTH_REQUIRE_M365_DOMAIN", "korenet.cloud")
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")

    module = _load_auth_module(module_name, module_path)
    app = Flask(module_name)
    module.register_auth(app, service_name="Auth Config Test")

    response = app.test_client().get("/auth/status")

    assert response.status_code == 200
    assert response.get_json() == {
        "service": "Auth Config Test",
        "m365_configured": True,
        "jwt_configured": False,
        "service_key_configured": False,
        "allow_all_m365_users": True,
        "required_domain": None,
        "tenant_id": "tenant-from-azuread",
    }


@pytest.mark.parametrize(("module_name", "module_path"), _AUTH_MODULES)
def test_portal_auth_can_still_fail_closed_to_domain_when_explicitly_configured(
    monkeypatch, module_name, module_path
):
    monkeypatch.setenv("AZURE_TENANT_ID", "tenant")
    monkeypatch.setenv("AZURE_CLIENT_ID", "client")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "secret")
    monkeypatch.setenv("AUTH_ALLOW_ALL_M365_USERS", "false")
    monkeypatch.setenv("AUTH_REQUIRE_M365_DOMAIN", "korenet.cloud")
    monkeypatch.setenv("AUTH_SESSION_SECRET", "test-session-secret")

    module = _load_auth_module(module_name, module_path)
    app = Flask(f"{module_name}_restricted")
    module.register_auth(app, service_name="Auth Config Test")

    response = app.test_client().get("/auth/status")

    assert response.status_code == 200
    data = response.get_json()
    assert data["allow_all_m365_users"] is False
    assert data["required_domain"] == "korenet.cloud"
    assert data["m365_configured"] is True
