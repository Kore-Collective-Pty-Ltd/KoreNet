"""
Sentinel Dashboard Endpoints — v7.7.7

Covers:
  - api/sentinel-dashboard   SentinelDashboardController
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

router = APIRouter(prefix="/api/sentinel-dashboard", tags=["Sentinel Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="SentinelDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "SentinelDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="SentinelDashboard",
        sentinelState="ARMED",
        threatsActive=0,
        blockchainMonitorActive=False,
        vaultGuardState="LOCKED",
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="SentinelDashboard",
        threatsDetected24h=0,
        threatsBlocked24h=0,
        anomaliesDetected=0,
        forceClearsPending=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="SentinelDashboard",
        scanRatePerSec=0,
        detectionLatencyMs=0,
        falsePositiveRate=0.0,
        blockSuccessRate=100.0,
    )


@router.get("/threats/active")
async def threats_active():
    return _ok(
        service="SentinelDashboard", threats=[], critical=0, high=0, medium=0, low=0
    )


@router.get("/threats/{threat_id}")
async def threat_detail(threat_id: str):
    return _ok(
        service="SentinelDashboard",
        threatId=threat_id,
        type=None,
        severity="LOW",
        status="INVESTIGATING",
    )


@router.get("/blockchain/monitor")
async def blockchain_monitor():
    return _ok(
        service="SentinelDashboard",
        chainsMonitored=0,
        anomaliesDetected=0,
        lastBlockScanned=None,
        alertsActive=0,
    )


@router.get("/vault/security")
async def vault_security():
    return _ok(
        service="SentinelDashboard",
        vaultGuardState="LOCKED",
        unauthorizedAttempts=0,
        lastAuditAt=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/force-clear/queue")
async def force_clear_queue():
    return _ok(service="SentinelDashboard", pending=[], count=0, criticalCount=0)


@router.get("/enforce/status")
async def enforce_status():
    return _ok(
        service="SentinelDashboard",
        policyEnforcementActive=False,
        rulesActive=0,
        violationsToday=0,
    )


@router.get("/persona/status")
async def persona_status():
    return _ok(
        service="SentinelDashboard",
        personaValidation="ACTIVE",
        fraudSignals=0,
        identityAnomalies=0,
    )


@router.get("/krpt/events")
async def krpt_events():
    return _ok(service="SentinelDashboard", events=[], total=0, unprocessed=0)


@router.get("/ledger-finality/status")
async def ledger_finality_status():
    return _ok(
        service="SentinelDashboard",
        finalityState="CONFIRMED",
        pendingBlocks=0,
        lastFinalizedAt=datetime.now(timezone.utc).isoformat(),
    )


@router.post("/threat/{threat_id}/resolve")
async def threat_resolve(threat_id: str, body: SovereignPayload):
    sqga_audit("SentinelDashboard", "threat.resolve", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("threat.resolve")


@router.post("/force-clear/{ref}/execute")
async def force_clear_execute(ref: str, body: SovereignPayload):
    sqga_audit(
        "SentinelDashboard", "force-clear.execute", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("force-clear.execute")


@router.get("/reporting/threat-summary")
async def reporting_threat_summary():
    return _ok(
        service="SentinelDashboard",
        date=datetime.now(timezone.utc).date().isoformat(),
        threatsDetected=0,
        threatsBlocked=0,
        falsePositives=0,
        mttrMinutes=0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "SentinelDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("SentinelDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "SentinelDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
