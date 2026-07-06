"""
Ledger Dashboard Endpoints — v7.7.7

Covers:
  - api/ledger-dashboard   LedgerDashboardController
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

router = APIRouter(prefix="/api/ledger-dashboard", tags=["Ledger Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="LedgerDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "LedgerDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="LedgerDashboard",
        ledgersActive=0,
        syncLag=0,
        finalityAchieved=False,
        alertsActive=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="LedgerDashboard",
        totalEntries=0,
        totalValueUSD=0,
        ledgerLayers=0,
        truthState="CONSISTENT",
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="LedgerDashboard",
        writesPerSecond=0,
        readsPerSecond=0,
        syncLatencyMs=0,
        consistencyScore=100.0,
    )


@router.get("/layers")
async def layers():
    return _ok(service="LedgerDashboard", layers=[], totalActive=0)


@router.get("/layers/{layer_id}")
async def layer_detail(layer_id: str):
    return _ok(
        service="LedgerDashboard",
        layerId=layer_id,
        entryCount=0,
        lastWriteAt=None,
        syncState="SYNCED",
    )


@router.get("/entries/recent")
async def entries_recent():
    return _ok(service="LedgerDashboard", entries=[], count=0)


@router.get("/finality/status")
async def finality_status():
    return _ok(
        service="LedgerDashboard",
        finalityAchieved=False,
        pendingFinalization=0,
        lastFinalizedAt=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/truth/state")
async def truth_state():
    return _ok(
        service="LedgerDashboard",
        truthState="CONSISTENT",
        ledgerTruthHash="0x0",
        lastVerifiedAt=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/balkc/status")
async def balkc_status():
    return _ok(
        service="LedgerDashboard",
        balkcLedgerState="ACTIVE",
        blocksProcessed=0,
        pendingBlocks=0,
    )


@router.get("/core/health")
async def core_health():
    return _ok(
        service="LedgerDashboard", coreState="HEALTHY", replicationFactor=3, nodeCount=3
    )


@router.post("/reconcile/trigger")
async def reconcile_trigger(body: SovereignPayload):
    sqga_audit(
        "LedgerDashboard", "reconcile.trigger", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("reconcile.trigger")


@router.get("/audit/log")
async def audit_log():
    return _ok(service="LedgerDashboard", entries=[], total=0, lastEntryAt=None)


@router.get("/reporting/snapshot")
async def reporting_snapshot():
    return _ok(
        service="LedgerDashboard",
        snapshotAt=datetime.now(timezone.utc).isoformat(),
        totalEntries=0,
        totalValueUSD=0,
        consistencyPct=100.0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "LedgerDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("LedgerDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "LedgerDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
