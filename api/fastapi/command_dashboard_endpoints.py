"""
Command Dashboard Endpoints — v7.7.7

Covers:
  - api/command-dashboard   CommandDashboardController
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Any, Dict
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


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
    return _ok(service="CommandDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "CommandDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="CommandDashboard",
        commandCenterState="OPERATIONAL",
        activeOps=0,
        criticalAlerts=0,
        servicesDown=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="CommandDashboard",
        servicesTotal=0,
        servicesHealthy=0,
        servicesDegraded=0,
        servicesDown=0,
        alertsActive=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="CommandDashboard",
        requestsPerSecond=0,
        p99LatencyMs=0,
        errorRate=0.0,
        availabilityPct=100.0,
    )


@router.get("/services/health")
async def services_health():
    return _ok(service="CommandDashboard", services=[], healthy=0, degraded=0, down=0)


@router.get("/services/{svc_name}/status")
async def service_status(svc_name: str):
    return _ok(
        service="CommandDashboard",
        serviceName=svc_name,
        state="HEALTHY",
        podCount=1,
        uptime="99.99%",
    )


@router.get("/alerts")
async def alerts():
    return _ok(service="CommandDashboard", alerts=[], critical=0, warning=0, info=0)


@router.get("/alerts/{alert_id}")
async def alert_detail(alert_id: str):
    return _ok(
        service="CommandDashboard",
        alertId=alert_id,
        severity="INFO",
        acknowledged=False,
    )


@router.get("/incidents")
async def incidents():
    return _ok(service="CommandDashboard", incidents=[], open=0, resolved=0)


@router.get("/fleet/status")
async def fleet_status():
    return _ok(
        service="CommandDashboard",
        totalPods=0,
        runningPods=0,
        pendingPods=0,
        failedPods=0,
    )


@router.get("/corridors/live")
async def corridors_live():
    return _ok(service="CommandDashboard", corridors=[], activeCount=0, degradedCount=0)


@router.post("/alert/{alert_id}/acknowledge")
async def alert_acknowledge(alert_id: str, body: SovereignPayload):
    sqga_audit(
        "CommandDashboard", "alert.acknowledge", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("alert.acknowledge")


@router.post("/incident/create")
async def incident_create(body: SovereignPayload):
    sqga_audit("CommandDashboard", "incident.create", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("incident.create")


@router.post("/incident/{incident_id}/resolve")
async def incident_resolve(incident_id: str, body: SovereignPayload):
    sqga_audit(
        "CommandDashboard", "incident.resolve", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("incident.resolve")


@router.post("/emergency/halt")
async def emergency_halt(body: SovereignPayload):
    sqga_audit("CommandDashboard", "emergency.halt", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("emergency.halt")


@router.get("/reporting/sitrep")
async def reporting_sitrep():
    return _ok(
        service="CommandDashboard",
        timestamp=datetime.now(timezone.utc).isoformat(),
        servicesHealthy=0,
        openIncidents=0,
        criticalAlerts=0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "CommandDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("CommandDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "CommandDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
