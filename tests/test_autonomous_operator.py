from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from starlette.requests import Request

from korenet_infrastructure.api import autonomous_operator_router as router
from korenet_infrastructure.services import autonomous_operator as service


REPO = Path(__file__).parents[1]


def _request(path: str) -> Request:
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": path,
            "headers": [],
            "query_string": b"",
            "path_params": {},
        }
    )
    request.state.principal = {"user_id": "operator-test", "auth_method": "lick"}
    return request


def _operator(monkeypatch: pytest.MonkeyPatch, evidence: dict) -> service.AutonomousOperator:
    monkeypatch.setattr(service, "LICK_HMAC_KEY", "test-only-signing-key")
    operator = service.AutonomousOperator(
        health_endpoints={"crm": "https://crm.example/health"},
        health_probe=lambda _: evidence,
    )
    monkeypatch.setattr(operator, "_publish_to_eventbus", lambda *_: None)
    return operator


def test_health_probe_uses_live_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    operator = _operator(
        monkeypatch,
        {"healthy": False, "latencyMs": 37, "error": "connection refused"},
    )

    result = operator.probe_system_health("crm")

    assert result.healthy is False
    assert result.latency_ms == 37
    assert result.error == "connection refused"


def test_audit_signing_fails_closed_without_lick_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "LICK_HMAC_KEY", "")

    with pytest.raises(RuntimeError, match="UNIVERSAL_LICK_HMAC_KEY"):
        service.OperatorAuditEntry(action="HEALTH_CHECK")


def test_router_is_mounted_before_sovereign_proxy() -> None:
    source = (REPO / "api" / "fastapi" / "router_bootstrap.py").read_text(
        encoding="utf-8"
    )

    assert source.index("autonomous_operator_router") < source.index(
        'sovereign_live_router = _import_router("sovereign_stack_live_proxy")'
    )


def test_router_is_mounted_in_production_app() -> None:
    source = (
        REPO / "korenet_infrastructure" / "api" / "app.py"
    ).read_text(encoding="utf-8")

    assert "app.include_router(autonomous_operator_router)" in source


def test_self_healing_is_a_gated_proposal_not_fake_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    operator = _operator(monkeypatch, {"healthy": True, "latencyMs": 4})

    result = operator._attempt_self_healing("ORCHESTRATION_FAILED", "orchestrator")

    assert result["attempted"] is True
    assert result["resolved"] is False
    assert result["confirmation_required"] is True
    assert result["disposition"] == "RUNBOOK_CONFIRMATION_REQUIRED"
    assert operator._errors_resolved == 0


@pytest.mark.parametrize(
    ("handler", "body", "expected_operation"),
    [
        (
            router.request_approval,
            router.ApprovalRequest(
                request_type="upgrade",
                description="Upgrade candidate",
            ),
            "/operator/approvals/request",
        ),
        (
            router.retry_orchestration,
            router.RetryOrchestrationRequest(orchestration_id="ORCH-1"),
            "/operator/orchestration/retry",
        ),
        (
            router.cancel_orchestration,
            router.RetryOrchestrationRequest(orchestration_id="ORCH-1"),
            "/operator/orchestration/cancel",
        ),
    ],
)
def test_interface_mutations_start_bpm(
    monkeypatch: pytest.MonkeyPatch,
    handler,
    body,
    expected_operation: str,
) -> None:
    observed = {}

    async def start(operation, payload, request, correlation_id=None):
        observed.update(operation=operation, payload=payload)
        return {"disposition": "BPM_PROCESS_STARTED", "executed": False}

    monkeypatch.setattr(router, "handle_sovereign_operation", start)

    result = asyncio.run(handler(body, _request("/api/v1/operator")))

    assert result == {"disposition": "BPM_PROCESS_STARTED", "executed": False}
    assert observed["operation"] == expected_operation