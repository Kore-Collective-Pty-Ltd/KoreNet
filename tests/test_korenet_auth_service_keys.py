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
