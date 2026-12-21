"""Tests for GBCC Ops dashboard health endpoint wiring."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[1]
MODULE_PATH = REPO / "api" / "fastapi" / "gbcc_ops_endpoints.py"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "gbcc_ops_endpoints_test", MODULE_PATH
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def gbcc_ops_module(monkeypatch):
    monkeypatch.delenv("GBCCOPSDASHBOARD_ENDPOINT", raising=False)
    monkeypatch.delenv("GBCC_ENDPOINT", raising=False)
    return _load_module()


@pytest.fixture
def gbcc_ops_client(gbcc_ops_module):
    app = FastAPI()
    app.include_router(gbcc_ops_module.router)
    return TestClient(app)


def test_gbcc_ops_health_missing_module_endpoint_returns_503(gbcc_ops_client):
    response = gbcc_ops_client.get("/api/gbcc/ops/health")
    assert response.status_code == 503
    body = response.json()
    assert body["service"] == "GBCCOpsDashboard"
    assert body["checks"]["moduleEndpoint"] == "missing"
    assert body["healthy"] is False


def test_gbcc_ops_health_configured_module_endpoint_returns_200(
    gbcc_ops_client, monkeypatch
):
    monkeypatch.setenv("GBCC_ENDPOINT", "http://gbcc.korenet.svc:80")
    response = gbcc_ops_client.get("/api/gbcc/ops/health")
    assert response.status_code == 200
    body = response.json()
    assert body["checks"]["moduleEndpoint"] == "configured"
    assert body["healthy"] is True


def test_gbcc_ops_readiness_probes_module_health(
    gbcc_ops_client, gbcc_ops_module, monkeypatch
):
    monkeypatch.setenv("GBCCOPSDASHBOARD_ENDPOINT", "http://gbcc.korenet.svc:80")

    with patch.object(
        gbcc_ops_module, "_probe_module_health", return_value="reachable"
    ):
        response = gbcc_ops_client.get("/api/gbcc/ops/readiness")

    assert response.status_code == 200
    body = response.json()
    assert body["checks"]["moduleEndpoint"] == "reachable"
    assert body["ready"] is True


def test_gbcc_ops_bank_acks_pending_endpoint(gbcc_ops_client, monkeypatch):
    monkeypatch.setenv("GBCC_ENDPOINT", "http://gbcc.korenet.svc:80")
    response = gbcc_ops_client.get("/api/gbcc/ops/bank-acks/pending")
    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "GBCCOpsDashboard"
    assert "pendingCount" in body
    assert body["status"] in ("PENDING_BANK_ACK", "NO_PENDING_ACKS", "BANK_ACK_CAPTURED")


def test_gbcc_ops_escalations_endpoint(gbcc_ops_client):
    response = gbcc_ops_client.get("/api/gbcc/ops/escalations")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert "escalationConfig" in body
