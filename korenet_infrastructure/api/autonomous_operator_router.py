"""Autonomous Operator API router — health, dashboard, error detection, approvals."""

from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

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


class TriggerRunbookRequest(BaseModel):
    runbookId: str = Field(..., alias="runbook_id", description="Runbook identifier")
    parameters: Dict[str, Any] = Field(
        default_factory=dict, description="Runbook parameters"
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
    return {
        "success": True,
        "service": "autonomous-operator",
        "status": op.status.value,
        "version": "7.7.7",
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
    cid = correlation_id or f"op-dash-{uuid.uuid4().hex[:8]}"
    return op.get_dashboard(correlation_id=cid)


@autonomous_operator_router.get("/systems/health")
async def probe_all_systems(
    correlation_id: Optional[str] = Query(
        default=None, alias="correlationId"
    ),
) -> Dict[str, Any]:
    """Probe health of all monitored systems."""
    op = _get_operator()
    cid = correlation_id or f"op-probe-{uuid.uuid4().hex[:8]}"
    return op.probe_all_systems(correlation_id=cid)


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
        "details": result.details,
        "checkedAt": result.checked_at,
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
    if not result.get("success"):
        raise HTTPException(status_code=503, detail=result)
    return result


@autonomous_operator_router.post("/runbooks/trigger")
async def trigger_runbook(body: TriggerRunbookRequest) -> Dict[str, Any]:
    """Trigger a runbook execution (requires confirmation gate)."""
    op = _get_operator()
    cid = body.correlationId or f"op-rb-{uuid.uuid4().hex[:8]}"
    result = op.trigger_runbook(
        runbook_id=body.runbookId,
        parameters=body.parameters,
        correlation_id=cid,
    )
    if not result.get("success"):
        raise HTTPException(status_code=422, detail=result)
    return result


@autonomous_operator_router.post("/approvals/request")
async def request_approval(body: ApprovalRequest) -> Dict[str, Any]:
    """Request approval for new software/integrations/upgrades."""
    op = _get_operator()
    cid = body.correlationId or f"op-apr-{uuid.uuid4().hex[:8]}"
    result = op.request_approval(
        request_type=body.requestType,
        description=body.description,
        details=body.details,
        correlation_id=cid,
    )
    if not result.get("success"):
        raise HTTPException(status_code=503, detail=result)
    return result


@autonomous_operator_router.post("/approvals/process")
async def process_approval(body: ProcessApprovalRequest) -> Dict[str, Any]:
    """Process an approval decision (YES/NO)."""
    op = _get_operator()
    cid = body.correlationId or f"op-aprp-{uuid.uuid4().hex[:8]}"
    result = op.process_approval(
        request_id=body.requestId,
        approved=body.approved,
        approver=body.approver,
        correlation_id=cid,
    )
    if not result.get("success"):
        raise HTTPException(status_code=404, detail=result)
    return result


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
    cid = correlation_id or f"op-audit-{uuid.uuid4().hex[:8]}"
    return op.get_audit_log(limit=limit, domain=domain, correlation_id=cid)


@autonomous_operator_router.get("/self-healing/actions")
async def list_self_healing_actions() -> Dict[str, Any]:
    """List registered self-healing actions."""
    op = _get_operator()
    return op.list_self_healing_actions()


@autonomous_operator_router.post("/orchestration/retry")
async def retry_orchestration(body: RetryOrchestrationRequest) -> Dict[str, Any]:
    """Retry a failed orchestration run."""
    op = _get_operator()
    cid = body.correlationId or f"op-orch-{uuid.uuid4().hex[:8]}"
    result = op.retry_orchestration(
        orchestration_id=body.orchestrationId,
        correlation_id=cid,
    )
    if not result.get("success"):
        raise HTTPException(status_code=503, detail=result)
    return result


@autonomous_operator_router.post("/orchestration/cancel")
async def cancel_orchestration(body: RetryOrchestrationRequest) -> Dict[str, Any]:
    """Cancel a running orchestration."""
    op = _get_operator()
    cid = body.correlationId or f"op-cancel-{uuid.uuid4().hex[:8]}"
    result = op.cancel_orchestration(
        orchestration_id=body.orchestrationId,
        correlation_id=cid,
    )
    if not result.get("success"):
        raise HTTPException(status_code=503, detail=result)
    return result
