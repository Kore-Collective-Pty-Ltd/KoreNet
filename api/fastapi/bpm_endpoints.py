"""
BPM Sovereign Dashboard Endpoints - v7.7.7

Exposes event-sourced BPM engine state at api/bpm for unified gateway routing.
Delegates to /api/v1/bpm (Business Suite) and ecosystem BPM bridge workflows.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from korenet_infrastructure.api.dashboard_live import (
    domain_from_module,
    live_action_ok,
    live_ok,
)

VERSION = "7.7.7"
_MODULE_DOMAIN = domain_from_module("bpm_endpoints")


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


class PayrollVisibilityWorkflow(BaseModel):
    payment_reference: str = Field(..., min_length=3)
    workflow_reference: str = Field(default="")
    bank_code: str = Field(default="FNB", description="SA beneficiary bank BIC/code")
    amount: float = Field(default=0.0)
    currency: str = Field(default="ZAR")
    restore_visibility: bool = True
    enable_spendability: bool = True


def _live(service: str, route: str, **kwargs):
    return live_ok(service, _MODULE_DOMAIN, route, version=VERSION, **kwargs)


def _live_post(service: str, route: str, body=None, **kwargs):
    params = dict(kwargs)
    if body is not None:
        params["body"] = body.model_dump() if hasattr(body, "model_dump") else body
    return live_action_ok(service, _MODULE_DOMAIN, route, version=VERSION, **params)


router = APIRouter(prefix="/api/bpm", tags=["BPM Sovereign Dashboard"])


@router.get("/health")
async def bpm_health():
    return _live("BPM", "health")


@router.get("/readiness")
async def bpm_readiness():
    return {"ready": True, "service": "BPM", "engine": "event-sourced"}


@router.get("/status")
async def bpm_status():
    return _live("BPM", "status")


@router.get("/overview")
async def bpm_overview():
    return _live("BPM", "overview")


@router.get("/metrics")
async def bpm_metrics():
    return _live("BPM", "metrics")


@router.get("/dashboard")
async def bpm_dashboard():
    return _live("BPM", "dashboard")


@router.get("/instances")
async def bpm_instances(status: str | None = Query(default=None)):
    from korenet_infrastructure.api.business_suite.bpm_router import _INSTANCES

    items = _INSTANCES.list(filters={"status": status} if status else None)
    return _live("BPM", "instances", instances=items, total=len(items))


@router.get("/tasks")
async def bpm_tasks(status: str | None = Query(default=None)):
    from korenet_infrastructure.api.business_suite.bpm_router import _TASKS

    items = _TASKS.list(filters={"status": status} if status else None)
    return _live("BPM", "tasks", tasks=items, total=len(items))


@router.get("/approvals")
async def bpm_approvals(status: str | None = Query(default=None)):
    from korenet_infrastructure.api.business_suite.bpm_router import _APPROVALS

    items = _APPROVALS.list(filters={"status": status} if status else None)
    return _live("BPM", "approvals", approvals=items, total=len(items))


@router.post("/workflows/payroll-visibility")
async def start_payroll_visibility_workflow(body: PayrollVisibilityWorkflow):
    """Start treasury-release + visibility BPM workflow for SA payroll (FNB corridor)."""
    from korenet_infrastructure.services.ecosystem_bpm_bridge import (
        persist_treasury_release_workflow,
        start_treasury_release_workflow,
    )

    correlation_id = body.workflow_reference or body.payment_reference
    wf = start_treasury_release_workflow(
        vault_id="MASTER",
        payment_id=body.payment_reference,
        uetr=correlation_id,
        correlation_id=correlation_id,
    )
    persist_treasury_release_workflow(
        wf,
        payment_reference=body.payment_reference,
        bank_code=body.bank_code,
        amount=body.amount,
        currency=body.currency,
        restore_visibility=body.restore_visibility,
        enable_spendability=body.enable_spendability,
    )
    return {
        "success": True,
        "status": "OK",
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": "BPM",
        "workflow": wf,
        "paymentReference": body.payment_reference,
        "bankCode": body.bank_code,
        "visibilityRestored": body.restore_visibility,
        "spendabilityEnabled": body.enable_spendability,
    }


@router.post("/lick/authenticate")
async def bpm_lick_authenticate(body: SovereignPayload):
    return _live_post("BPM", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def bpm_gfo_execute(body: SovereignPayload):
    return _live_post("BPM", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def bpm_cross_integration_sync(body: SovereignPayload):
    return _live_post("BPM", "cross-integration/sync", body=body)
