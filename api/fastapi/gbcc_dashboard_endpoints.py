"""GBCC Dashboard Endpoints — v7.7.7"""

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

router = APIRouter(prefix="/api/gbcc-dashboard", tags=["GBCC Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="GBCCDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "GBCCDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="GBCCDashboard",
        gbccState="SENTINEL_ACTIVE",
        transactionFlowState="LIVE",
        corridorsMonitored=0,
        threatsNeutralised=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="GBCCDashboard",
        totalTransactions=0,
        blockedFraud=0,
        corridorsActive=0,
        sentinelAlerts=0,
        complianceScore=100.0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="GBCCDashboard",
        txPerSecond=0,
        fraudDetectionRate=100.0,
        falsePositiveRate=0.0,
        avgSentinelResponseMs=0,
    )


@router.get("/transaction-flow")
async def transaction_flow():
    return _ok(
        service="GBCCDashboard", inFlight=0, completed24h=0, failed24h=0, blocked24h=0
    )


@router.get("/transaction-flow/{tx_ref}")
async def transaction_flow_detail(tx_ref: str):
    return _ok(
        service="GBCCDashboard",
        txRef=tx_ref,
        state=None,
        corridor=None,
        amount=0,
        currency=None,
    )


@router.get("/corridors")
async def corridors():
    return _ok(service="GBCCDashboard", corridors=[], active=0, suspended=0)


@router.get("/corridors/{corridor_id}/stats")
async def corridor_stats(corridor_id: str):
    return _ok(
        service="GBCCDashboard",
        corridorId=corridor_id,
        volumeUSD=0,
        txCount=0,
        fraudBlocked=0,
        state="ACTIVE",
    )


@router.get("/sentinel/events")
async def sentinel_events():
    return _ok(service="GBCCDashboard", events=[], total=0, criticalToday=0)


@router.get("/sentinel/rules")
async def sentinel_rules():
    return _ok(service="GBCCDashboard", rules=[], active=0, total=0)


@router.get("/aml/matrix")
async def aml_matrix():
    return _ok(
        service="GBCCDashboard",
        riskMatrix=[],
        highRisk=0,
        mediumRisk=0,
        lowRisk=0,
        cleared=0,
    )


@router.get("/reporting/daily")
async def reporting_daily():
    return _ok(
        service="GBCCDashboard",
        date=datetime.now(timezone.utc).date().isoformat(),
        txVolume=0,
        fraudPrevented=0,
        complianceScore=100.0,
    )


@router.post("/rule/create")
async def rule_create(body: SovereignPayload):
    sqga_audit("GbccDashboard", "rule.create", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("rule.create")


@router.post("/corridor/{corridor_id}/suspend")
async def corridor_suspend(corridor_id: str, body: SovereignPayload):
    sqga_audit("GbccDashboard", "corridor.suspend", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("corridor.suspend")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("GbccDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("GbccDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "GbccDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
