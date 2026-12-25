"""
Governance Dashboard Endpoints — v7.7.7

Covers:
  - api/governance-dashboard   GovernanceDashboardController
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, HTTPException
from korenet_infrastructure.api.dashboard_live import (domain_from_module,
                                                       live_action_ok,
                                                       live_health, live_ok,
                                                       live_readiness)
from pydantic import BaseModel

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


_MODULE_DOMAIN = domain_from_module("governance_dashboard_endpoints")


def _live(service: str, route: str, **kwargs):
    return live_ok(service, _MODULE_DOMAIN, route, version=VERSION, **kwargs)


def _live_post(service: str, route: str, body=None, **kwargs):
    params = dict(kwargs)
    if body is not None:
        params["body"] = body.model_dump() if hasattr(body, "model_dump") else body
    return live_action_ok(service, _MODULE_DOMAIN, route, version=VERSION, **params)


def _ok(**kwargs: Any) -> Dict[str, Any]:
    return {
        "success": True,
        "status": "OK",
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **kwargs,
    }


def _backend_required(operation: str):
    """Fail-closed: this dashboard has no wired backend, so it refuses to
    fabricate a successful state change. State-change POST operations return 503
    until a real backend is connected - no fabricated success, no local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "dashboard_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live backend. This endpoint will not "
                "fabricate success (fail-closed)."
            ),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/governance-dashboard", tags=["Governance Dashboard"])


@router.get("/health")
async def health():
    return live_health("GovernanceDashboard", "governance-dashboard")


@router.get("/readiness")
async def readiness():
    return live_readiness("GovernanceDashboard", "governance-dashboard")


@router.get("/status")
async def status():
    return _live("GovernanceDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("GovernanceDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("GovernanceDashboard", "metrics")


@router.get("/proposals")
async def proposals():
    return _live("GovernanceDashboard", "proposals")


@router.get("/proposals/{proposal_id}")
async def proposal_detail(proposal_id: str):
    return _live(
        "GovernanceDashboard", "proposals/{proposal_id}", proposal_id=proposal_id
    )


@router.get("/votes")
async def votes():
    return _live("GovernanceDashboard", "votes")


@router.get("/validators")
async def validators():
    return _live("GovernanceDashboard", "validators")


@router.get("/dao/status")
async def dao_status():
    return _live("GovernanceDashboard", "dao/status")


@router.get("/policies")
async def policies():
    return _live("GovernanceDashboard", "policies")


@router.get("/compliance/rules")
async def compliance_rules():
    return _live("GovernanceDashboard", "compliance/rules")


@router.post("/proposal/create")
async def proposal_create(body: SovereignPayload):
    return _live_post("GovernanceDashboard", "proposal/create", body=body)


@router.post("/proposal/{proposal_id}/vote")
async def proposal_vote(proposal_id: str, body: SovereignPayload):
    return _live_post(
        "GovernanceDashboard",
        "proposal/{proposal_id}/vote",
        body=body,
        proposal_id=proposal_id,
    )


@router.post("/proposal/{proposal_id}/execute")
async def proposal_execute(proposal_id: str, body: SovereignPayload):
    return _live_post(
        "GovernanceDashboard",
        "proposal/{proposal_id}/execute",
        body=body,
        proposal_id=proposal_id,
    )


@router.get("/reporting/summary")
async def reporting_summary():
    return _live("GovernanceDashboard", "reporting/summary")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("GovernanceDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("GovernanceDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("GovernanceDashboard", "cross-integration/sync", body=body)
