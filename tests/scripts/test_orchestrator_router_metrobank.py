from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.responses import JSONResponse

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
    from korenet_infrastructure.api import orchestrator_router as router_module

    forwarded = []

    async def proxy(method, path, request, *, json_body):
        assert method == "POST"
        assert path == request.url.path
        assert json_body == await request.json()
        assert request.headers["Authorization"] == "Bearer test-only"
        forwarded.append(path)
        return JSONResponse(
            {"status": "UPSTREAM_PENDING", "success": False},
            status_code=app.state.upstream_status,
        )

    monkeypatch.setattr(router_module, "proxy_to_korenet_api", proxy)
    app = FastAPI()
    app.state.upstream_status = 202
    app.include_router(router_module.orchestrator_router)
    with TestClient(app) as client:
        client.headers.update({"Authorization": "Bearer test-only"})
        yield client
    assert len(forwarded) == 1


@pytest.mark.parametrize("status", [403, 503])
def test_orchestrator_preserves_upstream_rejection(orchestrator_client, status):
    orchestrator_client.app.state.upstream_status = status
    response = orchestrator_client.post(
        "/api/v1/settlement/execute", json={"koreId": "test-record"}
    )
    assert response.status_code == status
    assert response.json()["success"] is False


def test_global_release_preflight_route(orchestrator_client: TestClient):
    resp = orchestrator_client.post(
        "/api/v1/orchestrator/global/release/preflight",
        json={"runbookId": runbook.RUNBOOK_ID, "phase": "RELEASE_PREFLIGHT"},
    )
    assert resp.status_code == 202
    assert resp.json() == {"status": "UPSTREAM_PENDING", "success": False}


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
    assert resp.status_code == 202
    assert resp.json() == {"status": "UPSTREAM_PENDING", "success": False}


def test_settlement_route_preserves_upstream_pending_result(
    orchestrator_client: TestClient,
):
    resp = orchestrator_client.post(
        "/api/v1/settlement/execute",
        json={
            "koreId": "KORE-TXN-MBTC-500M-CHF-FIDELITER",
            "uetr": "a9a16f40-fb5c-4b89-9b4a-4dd40935d7aa",
            "amount": "500000000",
            "currency": "CHF",
            "rail": "SWIFT",
        },
    )
    assert resp.status_code == 202
    assert resp.json() == {"status": "UPSTREAM_PENDING", "success": False}


def test_settlement_route_forwards_validation_to_upstream(
    orchestrator_client: TestClient,
):
    resp = orchestrator_client.post(
        "/api/v1/settlement/execute",
        json={"amount": "500000000", "currency": "CHF"},
    )
    assert resp.status_code == 202
    assert resp.json() == {"status": "UPSTREAM_PENDING", "success": False}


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


def test_gfo777_route_does_not_invent_finality(orchestrator_client: TestClient):
    resp = orchestrator_client.post(
        "/api/v1/orchestrator/gfo777/force",
        json={
            "operation": "FORCED_FINALITY",
            "runbookId": runbook.RUNBOOK_ID,
            "koreId": "KORE-TXN-MBTC-500M-CHF-FIDELITER",
        },
    )
    assert resp.status_code == 202
    assert resp.json() == {"status": "UPSTREAM_PENDING", "success": False}
