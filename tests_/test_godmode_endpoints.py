"""Tests for GODMODE health endpoint."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[1]
MODULE_PATH = REPO / "api" / "fastapi" / "godmode_endpoints.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("godmode_endpoints_test", MODULE_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def godmode_client(monkeypatch):
    monkeypatch.delenv("KORENET_SOVEREIGN_AUTHORITY", raising=False)
    monkeypatch.delenv("KORENET_GODMODE_TOGGLE", raising=False)
    monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)
    module = _load_module()
    app = FastAPI()
    app.include_router(module.router)
    return TestClient(app)


def test_godmode_health_missing_authority_returns_503(godmode_client):
    response = godmode_client.get("/api/v1/godmode/health")
    assert response.status_code == 503
    body = response.json()
    assert body["service"] == "GodmodeOrchestrator"
    assert body["healthy"] is False


def test_godmode_health_configured_returns_200(godmode_client, monkeypatch):
    monkeypatch.setenv("KORENET_SOVEREIGN_AUTHORITY", "ASSERTED")
    monkeypatch.setenv("KORENET_GODMODE_TOGGLE", "ON")
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "0x" + "11" * 32)
    monkeypatch.setenv("KORENET_MTLS_CLIENT_FINGERPRINT", "a" * 64)
    monkeypatch.setenv("KORENET_MTLS_ALLOWED_FINGERPRINTS", "a" * 64)
    monkeypatch.setenv("KORENET_JWT_SUPERADMIN_SUBJECT", "ops@korenet.cloud")
    monkeypatch.setenv("KORENET_QUANTUM_HANDSHAKE_NONCE", "deadbeef" * 8)

    response = godmode_client.get("/api/v1/godmode/health")
    assert response.status_code == 200
    body = response.json()
    assert body["healthy"] is True
    assert body["checks"]["godmodeToggle"] == "ON"
