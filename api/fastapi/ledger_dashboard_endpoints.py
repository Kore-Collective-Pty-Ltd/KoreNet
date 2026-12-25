"""
Ledger Dashboard Endpoints — v7.7.7

Covers:
  - api/ledger-dashboard   LedgerDashboardController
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


_MODULE_DOMAIN = domain_from_module("ledger_dashboard_endpoints")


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

router = APIRouter(prefix="/api/ledger-dashboard", tags=["Ledger Dashboard"])


@router.get("/health")
async def health():
    return live_health("LedgerDashboard", "ledger-dashboard")


@router.get("/readiness")
async def readiness():
    return live_readiness("LedgerDashboard", "ledger-dashboard")


@router.get("/status")
async def status():
    return _live("LedgerDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("LedgerDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("LedgerDashboard", "metrics")


@router.get("/layers")
async def layers():
    return _live("LedgerDashboard", "layers")


@router.get("/layers/{layer_id}")
async def layer_detail(layer_id: str):
    return _live("LedgerDashboard", "layers/{layer_id}", layer_id=layer_id)


@router.get("/entries/recent")
async def entries_recent():
    return _live("LedgerDashboard", "entries/recent")


@router.get("/finality/status")
async def finality_status():
    return _live("LedgerDashboard", "finality/status")


@router.get("/truth/state")
async def truth_state():
    return _live("LedgerDashboard", "truth/state")


@router.get("/balkc/status")
async def balkc_status():
    return _live("LedgerDashboard", "balkc/status")


@router.get("/core/health")
async def core_health():
    return _live("LedgerDashboard", "core/health")


@router.post("/reconcile/trigger")
async def reconcile_trigger(body: SovereignPayload):
    return _live_post("LedgerDashboard", "reconcile/trigger", body=body)


@router.get("/audit/log")
async def audit_log():
    return _live("LedgerDashboard", "audit/log")


@router.get("/reporting/snapshot")
async def reporting_snapshot():
    return _live("LedgerDashboard", "reporting/snapshot")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("LedgerDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("LedgerDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("LedgerDashboard", "cross-integration/sync", body=body)
