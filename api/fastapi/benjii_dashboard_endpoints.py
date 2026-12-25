"""
Benjii Dashboard Endpoints — v7.7.7

Covers:
  - api/benjii-dashboard   BenjiiDashboardController
  (Strategic AI orchestrator — Q.U.E.S.T. + quantum finance)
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


_MODULE_DOMAIN = domain_from_module("benjii_dashboard_endpoints")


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

router = APIRouter(prefix="/api/benjii-dashboard", tags=["Benjii Dashboard"])


@router.get("/health")
async def health():
    return live_health("BenjiiDashboard", "benjii_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("BenjiiDashboard", "benjii_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("BenjiiDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("BenjiiDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("BenjiiDashboard", "metrics")


@router.get("/quest/status")
async def quest_status():
    return _live("BenjiiDashboard", "quest/status")


@router.get("/quest/operators")
async def quest_operators():
    return _live("BenjiiDashboard", "quest/operators")


@router.get("/allocation/positions")
async def allocation_positions():
    return _live("BenjiiDashboard", "allocation/positions")


@router.get("/command-center/ops")
async def command_center_ops():
    return _live("BenjiiDashboard", "command-center/ops")


@router.get("/quantum/architecture")
async def quantum_architecture():
    return _live("BenjiiDashboard", "quantum/architecture")


@router.get("/blockchain/integrations")
async def blockchain_integrations():
    return _live("BenjiiDashboard", "blockchain/integrations")


@router.get("/frontend/status")
async def frontend_status():
    return _live("BenjiiDashboard", "frontend/status")


@router.post("/quest/operator-command")
async def quest_operator_command(body: SovereignPayload):
    return _live_post("BenjiiDashboard", "quest/operator-command", body=body)


@router.post("/allocation/approve")
async def allocation_approve(body: SovereignPayload):
    return _live_post("BenjiiDashboard", "allocation/approve", body=body)


@router.get("/reporting/strategic")
async def reporting_strategic():
    return _live("BenjiiDashboard", "reporting/strategic")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("BenjiiDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("BenjiiDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("BenjiiDashboard", "cross-integration/sync", body=body)
