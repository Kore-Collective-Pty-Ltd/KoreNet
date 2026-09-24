"""Autonomous Operator API router — health, dashboard, error detection, approvals."""

from __future__ import annotations

import sys
import uuid
import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

# governed_sovereign_operations lives in api/fastapi, fail-closed impl. Import
# is PYTHONPATH-independent (production sets PYTHONPATH=/app/api/fastapi:...,
# but CI/pytest does not) — resolve the directory relative to this file, same
# convention as the bank_dashboard_endpoints import in api/app.py.
_fastapi_dir = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "api",
    "fastapi",
)
if _fastapi_dir not in sys.path:
    sys.path.insert(0, _fastapi_dir)

from governed_sovereign_operations import handle_sovereign_operation

from korenet_infrastructure.services.autonomous_operator import (
    AutonomousOperator,
    OperatorStatus,
)

autonomous_operator_router = APIRouter(
    prefix="/api/v1/operator",
    tags=["Autonomous Operator"],
)

_operator: Optional[AutonomousOperator] = None


def _get_operator() -> AutonomousOperator:
    global _operator
    if _operator is None:
        _operator = AutonomousOperator()
    return _operator


# ── Request models ────────────────────────────────────────────────────


class DetectErrorRequest(BaseModel):
    errorType: str = Field(..., description="Type of error detected")
    domain: str = Field(..., description="System domain (payment, settlement, etc.)")
    details: Dict[str, Any] = Field(default_factory=dict, description="Error details")
    correlationId: Optional[str] = Field(
        default=None, alias="correlation_id", description="Correlation ID for tracing"
    )

    model_config = {"populate_by_name": True}


class StartWorkflowRequest(BaseModel):
    operation: str = Field(..., description="Governed operator workflow operation")
    parameters: Dict[str, Any] = Field(
        default_factory=dict, description="Workflow parameters"
    )
    correlationId: Optional[str] = Field(
        default=None, alias="correlation_id", description="Correlation ID"
    )

    model_config = {"populate_by_name": True}


class ApprovalRequest(BaseModel):
    requestType: str = Field(
        ..., alias="request_type", description="Type of approval request"
    )
    description: str = Field(..., description="What is being requested")
    details: Dict[str, Any] = Field(
        default_factory=dict, description="Additional details"
    )
    correlationId: Optional[str] = Field(
        default=None, alias="correlation_id", description="Correlation ID"
    )

    model_config = {"populate_by_name": True}


class ProcessApprovalRequest(BaseModel):
    requestId: str = Field(
        ..., alias="request_id", description="Approval request ID"
    )
    approved: bool = Field(..., description="Whether the request is approved")
    approver: str = Field(..., description="Who is approving")
    correlationId: Optional[str] = Field(
        default=None, alias="correlation_id", description="Correlation ID"
    )

    model_config = {"populate_by_name": True}


class RetryOrchestrationRequest(BaseModel):
    orchestrationId: str = Field(
        ..., alias="orchestration_id", description="Orchestration run ID"
    )
    correlationId: Optional[str] = Field(
        default=None, alias="correlation_id", description="Correlation ID"
    )

    model_config = {"populate_by_name": True}


# ── Endpoints ─────────────────────────────────────────────────────────


@autonomous_operator_router.get("/health")
async def operator_health() -> Dict[str, Any]:
    """Autonomous Operator health probe."""
    op = _get_operator()
    signing_configured = bool(os.getenv("UNIVERSAL_LICK_HMAC_KEY"))
    return {
        "success": signing_configured,
        "service": "autonomous-operator",
        "status": "READY" if signing_configured else "NOT_READY",
        "version": "7.7.8",
        "monitoredSystems": op.monitored_system_count,
        "signingConfigured": signing_configured,
        "capabilities": [
            "health-monitoring",
            "error-detection",
            "self-healing",
            "runbook-execution",
            "approval-workflow",
            "orchestrator-control",
        ],
    }


@autonomous_operator_router.get("/dashboard")
async def operator_dashboard(
    correlation_id: Optional[str] = Query(
        default=None, alias="correlationId"
    ),
) -> Dict[str, Any]:
    """Operational dashboard with system-wide status."""
    op = _get_operator()
    return op.get_dashboard()


@autonomous_operator_router.get("/systems/health")
async def probe_all_systems(
    correlation_id: Optional[str] = Query(
        default=None, alias="correlationId"
    ),
) -> Dict[str, Any]:
    """Probe health of all monitored systems."""
    op = _get_operator()
    return op.probe_all_systems()


@autonomous_operator_router.get("/systems/{system}/health")
async def probe_system_health(system: str) -> Dict[str, Any]:
    """Probe health of a specific system domain."""
    op = _get_operator()
    result = op.probe_system_health(system)
    return {
        "success": True,
        "system": result.system,
        "healthy": result.healthy,
        "latencyMs": result.latency_ms,
        "error": result.error,
        "checkedAt": result.timestamp,
    }


@autonomous_operator_router.post("/errors/detect")
async def detect_error(body: DetectErrorRequest) -> Dict[str, Any]:
    """Detect and route an error, attempt self-healing if possible."""
    op = _get_operator()
    cid = body.correlationId or f"op-err-{uuid.uuid4().hex[:8]}"
    result = op.detect_error(
        error_type=body.errorType,
        domain=body.domain,
        details=body.details,
        correlation_id=cid,
    )
    return result


@autonomous_operator_router.post("/runbooks/trigger")
async def start_workflow(
    body: StartWorkflowRequest,
    request: Request,
) -> Dict[str, Any]:
    """Compatibility route that starts BPM; interfaces never execute runbooks."""
    cid = body.correlationId or f"op-rb-{uuid.uuid4().hex[:8]}"
    operation = body.operation.strip().strip("/")
    if not operation:
        raise HTTPException(status_code=422, detail="operation is required")
    return await handle_sovereign_operation(
        f"/operator/{operation}",
        body.parameters,
        request,
        correlation_id=cid,
    )


@autonomous_operator_router.post("/approvals/request")
async def request_approval(
    body: ApprovalRequest,
    request: Request,
) -> Dict[str, Any]:
    """Start a durable BPM approval workflow."""
    cid = body.correlationId or f"op-apr-{uuid.uuid4().hex[:8]}"
    return await handle_sovereign_operation(
        "/operator/approvals/request",
        body.model_dump(by_alias=True),
        request,
        correlation_id=cid,
    )


@autonomous_operator_router.post("/approvals/process")
async def process_approval(
    body: ProcessApprovalRequest,
    request: Request,
) -> Dict[str, Any]:
    """Submit an approval decision to the durable BPM workflow."""
    cid = body.correlationId or f"op-aprp-{uuid.uuid4().hex[:8]}"
    return await handle_sovereign_operation(
        "/operator/approvals/process",
        body.model_dump(by_alias=True),
        request,
        correlation_id=cid,
    )


@autonomous_operator_router.get("/approvals")
async def list_approvals(
    status: Optional[str] = Query(default=None, description="Filter by status"),
) -> Dict[str, Any]:
    """List pending and historical approval requests."""
    op = _get_operator()
    return op.list_approval_requests(status_filter=status)


@autonomous_operator_router.get("/audit-log")
async def get_audit_log(
    limit: int = Query(default=50, ge=1, le=500, description="Max entries"),
    domain: Optional[str] = Query(default=None, description="Filter by domain"),
    correlation_id: Optional[str] = Query(
        default=None, alias="correlationId"
    ),
) -> Dict[str, Any]:
    """Retrieve LICK-signed audit log entries."""
    op = _get_operator()
    return {"entries": op.get_audit_log(limit=limit, domain=domain)}


@autonomous_operator_router.get("/self-healing/actions")
async def list_self_healing_actions() -> Dict[str, Any]:
    """List registered self-healing actions."""
    op = _get_operator()
    return op.list_self_healing_actions()


@autonomous_operator_router.post("/orchestration/retry")
async def retry_orchestration(
    body: RetryOrchestrationRequest,
    request: Request,
) -> Dict[str, Any]:
    """Start a governed BPM request to retry an orchestration."""
    cid = body.correlationId or f"op-orch-{uuid.uuid4().hex[:8]}"
    return await handle_sovereign_operation(
        "/operator/orchestration/retry",
        body.model_dump(by_alias=True),
        request,
        correlation_id=cid,
    )


@autonomous_operator_router.post("/orchestration/cancel")
async def cancel_orchestration(
    body: RetryOrchestrationRequest,
    request: Request,
) -> Dict[str, Any]:
    """Start a governed BPM request to cancel an orchestration."""
    cid = body.correlationId or f"op-cancel-{uuid.uuid4().hex[:8]}"
    return await handle_sovereign_operation(
        "/operator/orchestration/cancel",
        body.model_dump(by_alias=True),
        request,
        correlation_id=cid,
    )
