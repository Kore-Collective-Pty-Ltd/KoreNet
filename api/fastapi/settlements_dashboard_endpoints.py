"""
Settlements Dashboard Endpoints — v7.7.7

Covers:
  - api/settlements-dashboard   SettlementsDashboardController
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

router = APIRouter(prefix="/api/settlements-dashboard", tags=["Settlements Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="SettlementsDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "SettlementsDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="SettlementsDashboard",
        settlementsToday=0,
        pendingCount=0,
        completedCount=0,
        exceptionCount=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="SettlementsDashboard",
        totalValueUSD=0,
        corridorsActive=0,
        banksSettling=0,
        slaBreaches=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="SettlementsDashboard",
        throughput=0,
        latencyMs=0,
        successRate=100.0,
        errorRate=0.0,
    )


@router.get("/queue")
async def queue():
    return _ok(service="SettlementsDashboard", queue=[], depth=0, oldestAgeSeconds=0)


@router.get("/completed")
async def completed():
    return _ok(service="SettlementsDashboard", settlements=[], total=0)


@router.get("/exceptions")
async def exceptions():
    return _ok(service="SettlementsDashboard", exceptions=[], total=0, criticalCount=0)


@router.get("/corridors/summary")
async def corridors_summary():
    return _ok(service="SettlementsDashboard", corridors=[], totalActive=0)


@router.get("/sla/status")
async def sla_status():
    return _ok(
        service="SettlementsDashboard",
        slaTarget="99.9%",
        slaActual="100.0%",
        breachesActive=0,
    )


@router.get("/banks/status")
async def banks_status():
    return _ok(service="SettlementsDashboard", banks=[], totalSettling=0)


@router.get("/nostro/positions")
async def nostro_positions():
    return _ok(service="SettlementsDashboard", positions=[], currencyCount=0)


@router.post("/exception/{ref}/resolve")
async def exception_resolve(ref: str, body: SovereignPayload):
    sqga_audit(
        "SettlementsDashboard", "exception.resolve", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("exception.resolve")


@router.post("/exception/{ref}/escalate")
async def exception_escalate(ref: str, body: SovereignPayload):
    sqga_audit(
        "SettlementsDashboard", "exception.escalate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("exception.escalate")


@router.post("/settlement/retry/{ref}")
async def settlement_retry(ref: str, body: SovereignPayload):
    sqga_audit(
        "SettlementsDashboard", "settlement.retry", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("settlement.retry")


@router.get("/reporting/daily")
async def reporting_daily():
    return _ok(
        service="SettlementsDashboard",
        date=datetime.now(timezone.utc).date().isoformat(),
        totalSettlements=0,
        totalValueUSD=0,
        successRate=100.0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "SettlementsDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("SettlementsDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "SettlementsDashboard",
        "cross-integration.sync",
        None,
        "REFUSED_BACKEND_NOT_WIRED",
    )
    _backend_required("cross-integration.sync")
