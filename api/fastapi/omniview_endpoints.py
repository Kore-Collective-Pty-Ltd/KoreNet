"""
OmniView Endpoints — v7.7.7

Covers:
  - api/omniview   OmniViewController  (Sovereign-grade panoramic platform monitoring)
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
    """Fail-closed: no live OmniView backend is wired, so state-changing
    operations refuse to fabricate success and return 503."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "omniview_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live OmniView backend. This endpoint "
                "will not fabricate success (fail-closed)."
            ),
        },
    )


def _backend_required(operation: str):
    """Fail-closed: no live OmniView monitoring backend (fleet/payment/settlement
    telemetry aggregator) is wired, so the panorama refuses to fabricate a
    successful acknowledgement, LICK auth or GFO execution. These return 503
    until a real backend is connected - no simulated success."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "omniview_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live OmniView monitoring backend. This "
                "endpoint will not fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/omniview", tags=["OmniView"])


@router.get("/health")
async def health():
    return _ok(service="OmniView", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "OmniView"}


@router.get("/status")
async def status():
    return _ok(
        service="OmniView",
        panoramaState="UNKNOWN",
        servicesMonitored=0,
        alertsActive=0,
        incidentsOpen=0,
        backendWired=False,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="OmniView",
        totalServices=0,
        healthy=0,
        degraded=0,
        down=0,
        lastSweepAt=None,
        backendWired=False,
    )


@router.get("/metrics")
async def metrics():
    # No telemetry backend: availability is unknown, NOT a fabricated 100%.
    return _ok(
        service="OmniView",
        platformAvailabilityPct=None,
        p99LatencyMs=None,
        errorRatePct=None,
        alertsLastHour=0,
        backendWired=False,
    )


@router.get("/fleet/panorama")
async def fleet_panorama():
    return _ok(
        service="OmniView", services=[], total=0, healthy=0, degraded=0, critical=0
    )


@router.get("/fleet/pods")
async def fleet_pods():
    return _ok(
        service="OmniView", total=0, running=0, pending=0, failed=0, crashlooping=0
    )


@router.get("/fleet/nodes")
async def fleet_nodes():
    return _ok(service="OmniView", nodes=[], total=0, ready=0, notReady=0)


@router.get("/payments/panorama")
async def payments_panorama():
    return _ok(
        service="OmniView",
        paymentsInFlight=0,
        settledToday=0,
        exceptionsActive=0,
        corridorsActive=0,
    )


@router.get("/settlement/panorama")
async def settlement_panorama():
    return _ok(
        service="OmniView",
        settlementQueue=0,
        pendingCount=0,
        completedToday=0,
        failedToday=0,
    )


@router.get("/corridors/panorama")
async def corridors_panorama():
    return _ok(
        service="OmniView",
        corridors=[],
        activeCount=0,
        degradedCount=0,
        suspendedCount=0,
    )


@router.get("/alerts/live")
async def alerts_live():
    return _ok(service="OmniView", alerts=[], critical=0, warning=0, info=0)


@router.get("/incidents/active")
async def incidents_active():
    return _ok(service="OmniView", incidents=[], count=0, criticalCount=0)


@router.get("/sla/panorama")
async def sla_panorama():
    # slaActualPct is unknown with no telemetry, NOT a fabricated perfect 100%.
    return _ok(
        service="OmniView",
        slaTargetPct=99.9,
        slaActualPct=None,
        breachesActive=0,
        breachesToday=0,
        backendWired=False,
    )


@router.get("/sentinel/overview")
async def sentinel_overview():
    # Do not assert sentinelState=ARMED without a live security-backend probe.
    return _ok(
        service="OmniView",
        sentinelState="UNKNOWN",
        threatsDetected=0,
        threatsBlocked=0,
        lastScanAt=None,
        backendWired=False,
    )


@router.get("/krpt/listener")
async def krpt_listener():
    return _ok(
        service="OmniView",
        krptListenerState="UNKNOWN",
        eventsReceived=0,
        lastEventAt=None,
        backendWired=False,
    )


@router.post("/alert/{alert_id}/acknowledge")
async def alert_acknowledge(alert_id: str, body: SovereignPayload):
    sqga_audit(
        "Omniview", "omniview.alert.acknowledge", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("omniview.alert.acknowledge")


@router.get("/reporting/sitrep")
async def reporting_sitrep():
    return _ok(
        service="OmniView",
        generatedAt=datetime.now(timezone.utc).isoformat(),
        platformState="UNKNOWN",
        servicesHealthy=0,
        criticalAlerts=0,
        slaBreaches=0,
        backendWired=False,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "Omniview", "omniview.lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("omniview.lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("Omniview", "omniview.gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("omniview.gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "Omniview", "omniview.cross_integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("omniview.cross_integration.sync")
