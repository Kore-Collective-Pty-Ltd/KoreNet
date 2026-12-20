"""Tests for sovereign and vault ecosystem orchestrators."""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("KORENET_JWT_SECRET", "test-jwt-secret-ecosystem")
os.environ.setdefault("KORENET_SIGNING_KEY", "dev-signing-key-0123456789abcdef")
os.environ.setdefault("KORE_LICK_HMAC_KEY", "test-lick-key-ecosystem")
os.environ.setdefault("KORENET_ADMIN_PASSWORD", "admin")
os.environ.setdefault("KORENET_SOVEREIGN_OVERRIDE_ALLOWED", "1")


@pytest.fixture(scope="module")
def client():
    from korenet_infrastructure.api.app import app

    return TestClient(app)


def test_vault_ecosystem_health(client: TestClient):
    resp = client.get("/api/v1/vault-ecosystem/health")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert body["gfoCode"] == "777"
    assert body["vaultFamilies"]["royal_dragon"]["count"] == 13


def test_vault_ecosystem_inventory(client: TestClient):
    resp = client.get("/api/v1/vault-ecosystem/inventory")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] >= 13
    assert "royal_dragon" in body


def test_vault_ecosystem_validate(client: TestClient):
    resp = client.post("/api/v1/vault-ecosystem/validate", json={"fail_closed": False})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["valid"] is True
    assert body["vaultInventoryTotal"] >= 29


def test_sovereign_ecosystem_health(client: TestClient):
    resp = client.get("/api/v1/sovereign/ecosystem/health")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert body["omega777"]["gfoCode"] == "777"
    assert body["dataPolicy"] == "LIVE_SOURCES_ONLY_NO_MOCKS"


def test_sovereign_ecosystem_enhance(client: TestClient):
    resp = client.post("/api/v1/sovereign/ecosystem/enhance")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["operation"] == "ENHANCE"
    assert body["vaultInventory"]["total"] >= 13
    assert "eternalLife" in body


def test_sovereign_ecosystem_validate(client: TestClient):
    resp = client.post(
        "/api/v1/sovereign/ecosystem/validate",
        json={"fail_closed": False},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "vaultValidation" in body
    assert body["omega777"]["sovereignMode"] == "ETERNAL_GODMODE"


def test_sovereign_ecosystem_monitor(client: TestClient):
    resp = client.get("/api/v1/sovereign/ecosystem/monitor")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert "crm" in body
    assert "projectManagement" in body
    assert body["dataPolicy"] == "LIVE_SOURCES_ONLY_NO_MOCKS"


def test_sovereign_ecosystem_deploy_manifest(client: TestClient):
    resp = client.get("/api/v1/sovereign/ecosystem/deploy-manifest")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "deploy" in body
    assert "vaultManifest" in body


def test_korechain_anchor_client_local_fallback(monkeypatch):
    from korenet_infrastructure.services import korechain_anchor_client

    monkeypatch.delenv("KORECHAIN_ENDPOINT", raising=False)
    monkeypatch.setattr(
        korechain_anchor_client, "_DEFAULT_ENDPOINTS", ("https://anchor.invalid",)
    )
    uetr = "00000000-0000-4000-8000-000000000001"
    with patch.object(korechain_anchor_client, "_http_post", return_value=None) as post:
        result = korechain_anchor_client.anchor_payload(
            kore_id="KORE-TEST-001",
            uetr=uetr,
            vault_id="KV-CRY-001",
            operation="TEST",
        )

    post.assert_called_once()
    assert "anchorHash" in result
    assert result["mode"] == "LOCAL_HASH"
    assert result["network"] == "korechain-local-fallback"
    assert result["uetr"] == uetr


@pytest.mark.parametrize("uetr", ["", "00000000-0000-0000-0000-000000000001"])
def test_korechain_anchor_rejects_invalid_uetr_before_transport(uetr):
    from korenet_infrastructure.services import korechain_anchor_client

    with patch.object(korechain_anchor_client, "_http_post") as post:
        with pytest.raises(ValueError):
            korechain_anchor_client.anchor_payload(kore_id="KORE-TEST-001", uetr=uetr)

    post.assert_not_called()


def test_fleet_health_probe_inventory_load():
    from korenet_infrastructure.services.fleet_health_probe import _load_inventory

    inv = _load_inventory()
    assert len(inv) > 10
    keys = {s.get("key") for s in inv}
    assert "vaults" in keys
    assert "payments" in keys


def test_regulatory_dashboard(client: TestClient):
    resp = client.get("/api/v1/sovereign/ecosystem/regulatory/dashboard")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["success"] is True
    assert "certifications" in body
    assert "registrations" in body
    assert "depository" in body
    assert "validations" in body


def test_regulatory_validate(client: TestClient):
    resp = client.post(
        "/api/v1/sovereign/ecosystem/regulatory/validate",
        json={"fail_closed": False},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "checks" in body
    assert "dashboard" in body


def test_topology_hydration_status(client: TestClient):
    resp = client.get("/api/v1/sovereign/ecosystem/topology/hydration-status")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body.get("available") is True
    assert body["dashboard"]["configured_banks"] == 18


def test_certifications_snapshot(client: TestClient):
    resp = client.get("/api/v1/sovereign/ecosystem/certifications")
    assert resp.status_code == 200, resp.text
    assert resp.json().get("available") is True


def test_apply_parallel_ecosystem(client: TestClient):
    resp = client.post(
        "/api/v1/sovereign/ecosystem/apply-parallel",
        json={"parallel": 4, "repeat": 2},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["operation"] == "APPLY_PARALLEL"
    assert body["parallel"] == 4
    assert body["repeat"] == 2
    assert len(body["rounds"]) == 2
    assert body["tasksPerRound"] > 50
    assert body["totalTasksExecuted"] == body["tasksPerRound"] * 2
    assert body["dataPolicy"] == "LIVE_SOURCES_ONLY_NO_MOCKS"
    assert body["omega777"]["gfoCode"] == "777"


def test_build_apply_tasks_coverage():
    from korenet_infrastructure.services.ecosystem_parallel_apply import (
        _build_apply_tasks,
    )

    tasks = _build_apply_tasks(correlation_id="test-cid")
    kinds = {t["kind"] for t in tasks}
    assert "fleet_probe" in kinds
    assert "internal_probe" in kinds
    assert "regulatory_snapshot" in kinds
    assert "orchestration_phase" in kinds
    assert "vault_validate" in kinds
    assert "life_rung" in kinds
    assert "life_ladder_full" in kinds
    assert "life_gate" in kinds
    assert len(tasks) >= 80


def test_fastapi_ingress_routes_include_sovereign_ecosystem():
    from pathlib import Path

    import yaml

    ingress_path = (
        Path(__file__).resolve().parents[1]
        / "Infrastructure/k8s/ingress/api-bank-doc-fastapi-routes.yaml"
    )
    operator_path = (
        Path(__file__).resolve().parents[1]
        / "Infrastructure/k8s/ingress/api-operator-onboarding-routes.yaml"
    )
    doc = yaml.safe_load(ingress_path.read_text(encoding="utf-8"))
    operator = yaml.safe_load(operator_path.read_text(encoding="utf-8"))
    paths = set()
    for manifest in (doc, operator):
        for rule in manifest["spec"]["rules"]:
            for p in rule["http"]["paths"]:
                paths.add(p["path"])
    required = {
        "/api/v1/sovereign/ecosystem",
        "/api/v1/vault-ecosystem",
        "/api/v1/sa-topology",
        "/api/v1/certification",
        "/api/payments/v1",
    }
    assert required.issubset(paths)


def test_public_prefixes_include_sovereign_ecosystem():
    from korenet_infrastructure.middleware.auth_middleware import PUBLIC_PREFIXES

    required = (
        "/api/v1/sovereign/ecosystem",
        "/api/v1/vault-ecosystem",
        "/api/v1/sovereign/stack",
    )
    for prefix in required:
        assert prefix in PUBLIC_PREFIXES


@patch("korenet_infrastructure.services.life_ecosystem_service.run_life_ladder_probe")
def test_life_ladder_dashboard_api(mock_probe, client: TestClient):
    from korenet_infrastructure.sovereign.life_ladder_probe import (
        LifeLadderProbeResult,
        LifeRungResult,
    )

    mock_probe.return_value = LifeLadderProbeResult(
        correlation_id="LIFE-API-TEST",
        timestamp_utc="2026-06-15T00:00:00Z",
        all_green=True,
        armed_for_cutover=True,
        rungs=[
            LifeRungResult("L", "Liquidity", "GREEN", True),
            LifeRungResult("I", "Identity", "GREEN", True),
            LifeRungResult("F", "Finality", "GREEN", True),
            LifeRungResult("E", "Evidence", "GREEN", True),
        ],
        blocking_findings=[],
    )

    resp = client.get("/api/v1/sovereign/ecosystem/life/ladder/dashboard")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["allGreen"] is True
    assert body["armedForCutover"] is True
    assert body["lifeLadder"] == {
        "L": "GREEN",
        "I": "GREEN",
        "F": "GREEN",
        "E": "GREEN",
    }
    assert body["omega777"]["gfoCode"] == "777"


@patch("korenet_infrastructure.services.life_ecosystem_service.run_life_ladder_probe")
def test_life_ladder_validate_api(mock_probe, client: TestClient):
    from korenet_infrastructure.sovereign.life_ladder_probe import (
        LifeLadderProbeResult,
        LifeRungResult,
    )

    mock_probe.return_value = LifeLadderProbeResult(
        correlation_id="LIFE-VAL-TEST",
        timestamp_utc="2026-06-15T00:00:00Z",
        all_green=True,
        armed_for_cutover=True,
        rungs=[
            LifeRungResult("L", "Liquidity", "GREEN", True),
            LifeRungResult("I", "Identity", "GREEN", True),
            LifeRungResult("F", "Finality", "GREEN", True),
            LifeRungResult("E", "Evidence", "GREEN", True),
        ],
        blocking_findings=[],
    )

    resp = client.post(
        "/api/v1/sovereign/ecosystem/life/ladder/validate",
        json={"fail_closed": False},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["valid"] is True
    assert body["status"] == "VALIDATED"
    assert len(body["checks"]) >= 6


@patch("korenet_infrastructure.services.life_ecosystem_service.run_life_ladder_probe")
def test_life_cutover_gate_api(mock_probe, client: TestClient):
    from korenet_infrastructure.sovereign.life_ladder_probe import (
        LifeLadderProbeResult,
        LifeRungResult,
    )

    mock_probe.return_value = LifeLadderProbeResult(
        correlation_id="LIFE-GATE-TEST",
        timestamp_utc="2026-06-15T00:00:00Z",
        all_green=False,
        armed_for_cutover=False,
        rungs=[LifeRungResult("L", "Liquidity", "RED", False, ["fail"])],
        blocking_findings=["L (Liquidity): fail"],
    )

    resp = client.get("/api/v1/sovereign/ecosystem/life/cutover-gate")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["gateStatus"] == "CLOSED"
    assert body["armedForCutover"] is False
