"""
Sentinel Dashboard Endpoints — v7.7.7

Covers:
  - api/sentinel-dashboard   SentinelDashboardController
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


_MODULE_DOMAIN = domain_from_module("sentinel_dashboard_endpoints")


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

router = APIRouter(prefix="/api/sentinel-dashboard", tags=["Sentinel Dashboard"])


@router.get("/health")
async def health():
    return live_health("SentinelDashboard", "sentinel-dashboard")


@router.get("/readiness")
async def readiness():
    return live_readiness("SentinelDashboard", "sentinel-dashboard")


@router.get("/status")
async def status():
    return _live("SentinelDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("SentinelDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("SentinelDashboard", "metrics")


@router.get("/threats/active")
async def threats_active():
    return _live("SentinelDashboard", "threats/active")


@router.get("/threats/{threat_id}")
async def threat_detail(threat_id: str):
    return _live("SentinelDashboard", "threats/{threat_id}", threat_id=threat_id)


@router.get("/blockchain/monitor")
async def blockchain_monitor():
    return _live("SentinelDashboard", "blockchain/monitor")


@router.get("/vault/security")
async def vault_security():
    return _live("SentinelDashboard", "vault/security")


@router.get("/force-clear/queue")
async def force_clear_queue():
    return _live("SentinelDashboard", "force-clear/queue")


@router.get("/enforce/status")
async def enforce_status():
    return _live("SentinelDashboard", "enforce/status")


@router.get("/persona/status")
async def persona_status():
    return _live("SentinelDashboard", "persona/status")


@router.get("/krpt/events")
async def krpt_events():
    return _live("SentinelDashboard", "krpt/events")


@router.get("/ledger-finality/status")
async def ledger_finality_status():
    return _live("SentinelDashboard", "ledger-finality/status")


@router.post("/threat/{threat_id}/resolve")
async def threat_resolve(threat_id: str, body: SovereignPayload):
    return _live_post(
        "SentinelDashboard",
        "threat/{threat_id}/resolve",
        body=body,
        threat_id=threat_id,
    )


@router.post("/force-clear/{ref}/execute")
async def force_clear_execute(ref: str, body: SovereignPayload):
    return _live_post(
        "SentinelDashboard", "force-clear/{ref}/execute", body=body, ref=ref
    )


@router.get("/reporting/threat-summary")
async def reporting_threat_summary():
    return _live("SentinelDashboard", "reporting/threat-summary")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("SentinelDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("SentinelDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("SentinelDashboard", "cross-integration/sync", body=body)
