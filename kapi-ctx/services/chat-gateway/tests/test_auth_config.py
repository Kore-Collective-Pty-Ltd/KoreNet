from __future__ import annotations

import asyncio
import sys
import types
from pathlib import Path

import pytest

_APP_ROOT = Path(__file__).resolve().parents[1]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from app.config import Settings  # noqa: E402
from app import main  # noqa: E402


def test_entra_auth_requires_complete_configuration(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CHAT_GATEWAY_ENTRA_CLIENT_ID", "client-id")
    monkeypatch.delenv("CHAT_GATEWAY_ENTRA_TENANT_ID", raising=False)
    monkeypatch.setenv("CHAT_GATEWAY_ENTRA_AUDIENCE", "api://korenet-production")

    assert Settings().entra_auth_enabled is False


def test_auth_config_returns_public_msal_contract(monkeypatch: pytest.MonkeyPatch):
    configured = types.SimpleNamespace(
        entra_auth_enabled=True,
        entra_client_id="client-id",
        entra_tenant_id="tenant-id",
        entra_audience="api://korenet-production",
        entra_scopes=("api://korenet-production/user_impersonation",),
        entra_redirect_uri="https://chat.korenet.cloud/auth/callback",
    )
    monkeypatch.setattr(main, "settings", configured)

    result = asyncio.run(main.auth_config())

    assert result == {
        "enabled": True,
        "clientId": "client-id",
        "tenantId": "tenant-id",
        "authority": "https://login.microsoftonline.com/tenant-id",
        "audience": "api://korenet-production",
        "scopes": ["api://korenet-production/user_impersonation"],
        "redirectUri": "https://chat.korenet.cloud/auth/callback",
    }