from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException
from starlette.requests import Request


FASTAPI_DIR = Path(__file__).parents[1] / "api" / "fastapi"
sys.path.insert(0, str(FASTAPI_DIR))

import atomic_settlement_endpoints as atomic
import blockchain_monitor_endpoints as blockchain
import control_plane_endpoints as control_plane
import governed_sovereign_operations as governed
import quest_sovereign_endpoints as quest
import router_bootstrap
from korenet_infrastructure.api import autonomous_operator_router as operator


def _request(path: str, correlation_id: str, principal=None) -> Request:
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": path,
            "headers": [(b"x-correlation-id", correlation_id.encode())],
            "query_string": b"",
            "path_params": {},
        }
    )
    if principal is not None:
        request.state.principal = principal
    return request


def test_route_inventory_is_preserved_without_hardcoded_ok_handlers():
    assert len(quest.router.routes) == 54
    assert len(atomic.router.routes) == 18
    assert len(blockchain.router.routes) == 18
    # atomic/blockchain are fail-closed dashboards: state-change POSTs must go
    # through _backend_required (503 backend_not_wired) rather than fabricating
    # success, and GETs may only return honest zero-state via _ok().
    for module in (atomic, blockchain):
        source = Path(module.__file__).read_text(encoding="utf-8")
        assert "_backend_required(" in source
    for module in (quest, atomic, blockchain):
        source = Path(module.__file__).read_text(encoding="utf-8")
        assert "runbooks_execute" not in source


def test_genuine_routers_mount_before_sovereign_catch_all():
    source = Path(router_bootstrap.__file__).read_text(encoding="utf-8")
    # quest_sovereign_endpoints is a legacy local stub surface: it must NOT be
    # mounted — /quest/* and sovereign paths are served by the live upstream
    # proxy (sovereign_stack_live_proxy -> KoreNet.API).
    assert '"quest_sovereign_endpoints"' not in source
    assert '_import_router("sovereign_stack_live_proxy")' in source


def test_agent_bank_wire_starts_bpm_instead_of_runbook(monkeypatch):
    calls = []

    async def bpm_call(request, method, path, correlation_id, body=None):
        calls.append((method, path, body))
        if path.endswith("/definitions") and method == "GET":
            return {
                "definitions": [
                    {"name": "Sovereign Banking Operation v1", "definition_id": "WFD-BANK"}
                ]
            }
        return {
            "instance_id": "WFI-BANK",
            "definition_id": "WFD-BANK",
            "current_state": "submitted",
            "status": "running",
        }

    monkeypatch.setattr(governed, "_bpm_call", bpm_call)
    result = asyncio.run(
        governed.handle_sovereign_operation(
            "/v1/gba/bank/wire",
            {"amount": "100.00", "currency": "ZAR"},
            _request(
                "/v1/gba/bank/wire",
                "1802bec2-a64b-4199-b80e-3ac177ea846c",
                {"user_id": "lick-service-account", "auth_method": "lick"},
            ),
        )
    )

    assert result["disposition"] == "BPM_PROCESS_STARTED"
    assert result["executed"] is False
    assert result["workflow"]["instance_id"] == "WFI-BANK"
    assert calls[-1][1] == "/api/v1/bpm/instances"
    assert calls[-1][2]["context"]["requestChannel"] == "agent"


def test_human_interface_starts_bpm_and_never_invokes_runbook(monkeypatch):
    calls = []

    async def bpm_call(request, method, path, correlation_id, body=None):
        calls.append((method, path, body))
        if path.endswith("/definitions") and method == "GET":
            return {"definitions": [{"name": "Sovereign Operation v1", "definition_id": "WFD-1"}]}
        return {
            "instance_id": "WFI-1",
            "definition_id": "WFD-1",
            "current_state": "submitted",
            "status": "running",
        }

    monkeypatch.setattr(governed, "_bpm_call", bpm_call)
    result = asyncio.run(
        governed.handle_sovereign_operation(
            "/sovereign/hydration/run",
            {"scope": "global"},
            _request(
                "/sovereign/hydration/run",
                "3ed6c212-9080-4670-98b1-d066fd144319",
                {"user_id": "human-1", "username": "operator", "auth_method": "jwt"},
            ),
        )
    )

    assert result["disposition"] == "BPM_PROCESS_STARTED"
    assert result["workflow"]["instance_id"] == "WFI-1"
    assert calls[-1][1] == "/api/v1/bpm/instances"


def test_atomic_metrics_reports_honest_zero_state():
    # No atomic-settlement backend is wired: the dashboard must report honest
    # zero-state rather than fabricating throughput.
    result = asyncio.run(atomic.metrics())
    assert result["service"] == "AtomicSettlement"
    assert result["swapsPerHour"] == 0


def test_atomic_state_change_fails_closed():
    # swap.initiate has no wired executor — it must 503, never fabricate a swap.
    with pytest.raises(HTTPException) as exc:
        asyncio.run(atomic.swap_initiate(atomic.SovereignPayload()))
    assert exc.value.status_code == 503


def test_blockchain_chain_detail_reports_unknown_without_rpc():
    # No RPC tip source is wired: chain health is honestly UNKNOWN at height 0.
    result = asyncio.run(blockchain.chain_detail("Bitcoin"))
    assert result["chainId"] == "Bitcoin"
    assert result["state"] == "UNKNOWN"
    assert result["blockHeight"] == 0


def test_control_plane_command_requires_lick_signature(monkeypatch):
    # Commands dispatch only through the LICK + runbook-confirmation gate.
    target = next(iter(control_plane._REGISTRY_BY_NAME))
    body = control_plane.ControlPlaneCommandRequest(
        runbook_id="RB-TEST-001",
        confirmation_phrase="CONFIRM RUNBOOK EXECUTION: RB-TEST-001",
        target_orchestrator=target,
        command="SYNC_STATE",
        payload={"scope": "read-model"},
        operator_id="operator",
        timestamp="2026-08-15T00:00:00Z",
    )
    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            control_plane.dispatch_command(body, x_lick_ts="0", x_lick_sig="bad")
        )
    assert exc.value.status_code == 401
    assert "runbook_id" in control_plane.ControlPlaneCommandRequest.model_fields
    assert "confirmation_phrase" in control_plane.ControlPlaneCommandRequest.model_fields


def test_operator_legacy_trigger_starts_bpm(monkeypatch):
    async def start(operation, payload, request, correlation_id=None):
        return {
            "disposition": "BPM_PROCESS_STARTED",
            "operation": operation,
            "correlationId": correlation_id,
        }

    monkeypatch.setattr(operator, "handle_sovereign_operation", start)
    body = operator.StartWorkflowRequest(
        operation="settlement/reconcile",
        parameters={"batch": "B-1"},
        correlation_id="operator-correlation",
    )
    result = asyncio.run(
        operator.start_workflow(
            body,
            _request(
                "/api/v1/operator/runbooks/trigger",
                "91617cd4-2938-478c-9436-97e8ce2ded17",
                {"user_id": "agent-1", "auth_method": "lick"},
            ),
        )
    )

    assert result["disposition"] == "BPM_PROCESS_STARTED"
    assert result["operation"] == "/operator/settlement/reconcile"