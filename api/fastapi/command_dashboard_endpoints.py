"""
Command Dashboard Endpoints — v7.7.7

Covers:
  - api/command-dashboard   CommandDashboardController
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


_MODULE_DOMAIN = domain_from_module("command_dashboard_endpoints")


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

router = APIRouter(prefix="/api/command-dashboard", tags=["Command Dashboard"])


@router.get("/health")
async def health():
    return live_health("CommandDashboard", "command_dashboard_endpoints")


@router.get("/readiness")
async def readiness():
    return live_readiness("CommandDashboard", "command_dashboard_endpoints")


@router.get("/status")
async def status():
    return _live("CommandDashboard", "status")


@router.get("/overview")
async def overview():
    return _live("CommandDashboard", "overview")


@router.get("/metrics")
async def metrics():
    return _live("CommandDashboard", "metrics")


@router.get("/services/health")
async def services_health():
    return _live("CommandDashboard", "services/health")


@router.get("/services/{svc_name}/status")
async def service_status(svc_name: str):
    return _live("CommandDashboard", "services/{svc_name}/status", svc_name=svc_name)


@router.get("/alerts")
async def alerts():
    return _live("CommandDashboard", "alerts")


@router.get("/alerts/{alert_id}")
async def alert_detail(alert_id: str):
    return _live("CommandDashboard", "alerts/{alert_id}", alert_id=alert_id)


@router.get("/incidents")
async def incidents():
    return _live("CommandDashboard", "incidents")


@router.get("/fleet/status")
async def fleet_status():
    return _live("CommandDashboard", "fleet/status")


@router.get("/corridors/live")
async def corridors_live():
    return _live("CommandDashboard", "corridors/live")


@router.post("/alert/{alert_id}/acknowledge")
async def alert_acknowledge(alert_id: str, body: SovereignPayload):
    return _live_post(
        "CommandDashboard", "alert/{alert_id}/acknowledge", body=body, alert_id=alert_id
    )


@router.post("/incident/create")
async def incident_create(body: SovereignPayload):
    return _live_post("CommandDashboard", "incident/create", body=body)


@router.post("/incident/{incident_id}/resolve")
async def incident_resolve(incident_id: str, body: SovereignPayload):
    return _live_post(
        "CommandDashboard",
        "incident/{incident_id}/resolve",
        body=body,
        incident_id=incident_id,
    )


@router.post("/emergency/halt")
async def emergency_halt(body: SovereignPayload):
    return _live_post("CommandDashboard", "emergency/halt", body=body)


@router.get("/reporting/sitrep")
async def reporting_sitrep():
    return _live("CommandDashboard", "reporting/sitrep")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    return _live_post("CommandDashboard", "lick/authenticate", body=body)


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    return _live_post("CommandDashboard", "gfo/execute", body=body)


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    return _live_post("CommandDashboard", "cross-integration/sync", body=body)
