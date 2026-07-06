from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[2]
RUNBOOK_PATH = (
    REPO / "runbooks" / "RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612.py"
)
_spec = importlib.util.spec_from_file_location(
    "metrobank_fideliter_runbook", RUNBOOK_PATH
)
assert _spec and _spec.loader
runbook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runbook)


@pytest.fixture()
def orchestrator_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("KORENET_JWT_SECRET", "dev-jwt-secret")
    monkeypatch.setenv("KORENET_SIGNING_KEY", "dev-signing-key-0123456789abcdef")
    # Use the suite-wide admin password (set by conftest). Do NOT override it to a
    # divergent value here: the module-level `app` singleton in
    # korenet_infrastructure.api.app bakes the admin user's password from
    # KORENET_ADMIN_PASSWORD at first import, and importing create_app below would
    # trigger that import. Forcing a different password poisons the shared admin
    # user for every later test that logs in with the conftest value.
    admin_password = os.environ.get("KORENET_ADMIN_PASSWORD", "admin")
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "dGVzdC1saWNrLWhtYWMta2V5LWJ5dGVzISE=")
    from korenet_infrastructure.api.app import create_app

    app = create_app()
    with TestClient(app) as client:
        login = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": admin_password},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]
        client.headers.update({"Authorization": f"Bearer {token}"})
        yield client


def test_global_release_preflight_route(orchestrator_client: TestClient):
    resp = orchestrator_client.post(
        "/api/v1/orchestrator/global/release/preflight",
        json={"runbookId": runbook.RUNBOOK_ID, "phase": "RELEASE_PREFLIGHT"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["phase"] == "RELEASE_PREFLIGHT"


def test_metrobank_corridor_handoff_route(orchestrator_client: TestClient):
    resp = orchestrator_client.post(
        "/api/v1/fleet/corridors/metrobank/handoff",
        json={
            "edgeNodeId": "edge-metrobank-southeastasia",
            "bankKey": "METROBANK",
            "currency": "CHF",
            "koreId": "KORE-TXN-MBTC-500M-CHF-FIDELITER",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["edgeNodeId"] == "edge-metrobank-southeastasia"
    assert body["status"] == "HANDOFF_ACK"


def test_settlement_execute_route_validates_and_acknowledges(
    orchestrator_client: TestClient,
):
    resp = orchestrator_client.post(
        "/api/v1/settlement/execute",
        json={
            "koreId": "KORE-TXN-MBTC-500M-CHF-FIDELITER",
            "uetr": "UETR-METROBANK-FIDELITER-001",
            "amount": "500000000",
            "currency": "CHF",
            "rail": "SWIFT",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["data"]["koreId"] == "KORE-TXN-MBTC-500M-CHF-FIDELITER"
    # Fail-closed: the route validates + records/acknowledges the settlement
    # request but does NOT settle it (no real settlement/GL engine wired), so it
    # must not claim SETTLED / glPosted. Honest acknowledgement contract:
    assert body["data"]["status"] == "RECORDED"
    assert body["data"]["glPosted"] is False


def test_settlement_execute_route_rejects_missing_kore_id(
    orchestrator_client: TestClient,
):
    resp = orchestrator_client.post(
        "/api/v1/settlement/execute",
        json={"amount": "500000000", "currency": "CHF"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is False
    assert body["error"] == "KoreId is required"


def test_runbook_dotnet_lick_canonical_matches_message_contract():
    payload = {"runbookId": "RB-TEST", "koreId": "KORE-1", "amount": 1}
    canonical = runbook._canonical_dotnet(payload)
    parsed = json.loads(canonical)
    assert "runbookId" in parsed
    assert "koreId" in parsed
    ts = "1716652800"
    sig = runbook._lick_seal(payload, timestamp=ts)
    assert sig != "LICK_KEY_NOT_SET"
    assert len(sig) == 64


def test_gfo777_force_returns_finality_status(orchestrator_client: TestClient):
    resp = orchestrator_client.post(
        "/api/v1/orchestrator/gfo777/force",
        json={
            "operation": "FORCED_FINALITY",
            "runbookId": runbook.RUNBOOK_ID,
            "koreId": "KORE-TXN-MBTC-500M-CHF-FIDELITER",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "SUBMITTED"
    assert body["finalityStatus"] == "FINALITY_CONFIRMED"
    assert body["executionState"] == "COMPLETED"
