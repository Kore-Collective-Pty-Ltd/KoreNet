from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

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
    for module in (quest, atomic, blockchain):
        source = Path(module.__file__).read_text(encoding="utf-8")
        assert "return _ok(" not in source
        assert "runbooks_execute" not in source


def test_genuine_routers_mount_before_sovereign_catch_all():
    source = Path(router_bootstrap.__file__).read_text(encoding="utf-8")
    quest_position = source.index('("quest_sovereign_endpoints"')
    proxy_position = source.index('sovereign_live_router = _import_router')
    assert quest_position < proxy_position
    assert '_import_router("gbcc_sentinel_endpoints")' not in source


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


def test_atomic_reads_canonical_korenet_api_path(monkeypatch):
    observed = {}

    async def proxy(method, path, request):
        observed.update(method=method, path=path)
        return {"source": path}

    monkeypatch.setattr(atomic, "proxy_to_korenet_api", proxy)
    result = asyncio.run(
        atomic.metrics(
            _request(
                "/api/atomic-settlement/metrics",
                "6cc53a94-cba8-47a5-a328-d73871289e71",
            )
        )
    )
    assert result == {"source": "/api/AtomicSettlement/metrics"}
    assert observed == {"method": "GET", "path": "/api/AtomicSettlement/metrics"}


def test_blockchain_reads_koreoracle_network_path(monkeypatch):
    observed = []

    async def oracle(request, path, correlation_id=None):
        observed.append(path)
        return {"height": 123, "source": "KoreOracle"}

    monkeypatch.setattr(blockchain, "koreoracle_get", oracle)
    result = asyncio.run(
        blockchain.chain_detail(
            "Bitcoin",
            _request(
                "/api/blockchain-monitor/chains/Bitcoin",
                "58ee32c1-2df3-4333-ab3d-39ab9427129d",
            ),
        )
    )
    assert result["height"] == 123
    assert observed == ["/api/v1/chain/bitcoin/block"]


def test_control_plane_command_starts_bpm_without_runbook_fields(monkeypatch):
    async def start(operation, payload, request, correlation_id=None):
        return {
            "correlationId": "cp-correlation",
            "workflow": {"instance_id": "WFI-CP", "current_state": "submitted"},
        }

    monkeypatch.setattr(control_plane, "handle_sovereign_operation", start)
    target = next(iter(control_plane._REGISTRY_BY_NAME))
    body = control_plane.ControlPlaneCommandRequest(
        target_orchestrator=target,
        command="SYNC_STATE",
        payload={"scope": "read-model"},
        operator_id="operator",
        timestamp="2026-08-15T00:00:00Z",
    )
    result = asyncio.run(
        control_plane.dispatch_command(
            body,
            _request(
                "/control-plane/command",
                "e57b6826-c203-43bb-9ebd-d45f2f4662c1",
                {"user_id": "human-1", "auth_method": "jwt"},
            ),
        )
    )

    assert result.status == "BPM_PROCESS_STARTED"
    assert result.workflow_id == "WFI-CP"
    assert "runbook" not in control_plane.ControlPlaneCommandRequest.model_fields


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