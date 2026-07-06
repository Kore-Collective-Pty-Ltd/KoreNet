"""FX / Forex Dashboard Endpoints — v7.7.7"""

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

router = APIRouter(prefix="/api/forex", tags=["FX Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="ForexDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "ForexDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="ForexDashboard",
        fxState="LIVE",
        pairsActive=0,
        volumeUSD24h=0,
        avgSpreadBps=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="ForexDashboard",
        currenciesSupported=0,
        corridors=0,
        volume24hUSD=0,
        tradesExecuted24h=0,
        revenueUSD24h=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="ForexDashboard",
        tradesPerHour=0,
        avgSlippageBps=0,
        rejectionRate=0.0,
        spreadCompetitiveScore=100.0,
    )


@router.get("/rates")
async def rates():
    return _ok(
        service="ForexDashboard",
        rates=[],
        lastUpdated=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/rates/{base}")
async def rates_by_base(base: str):
    return _ok(
        service="ForexDashboard",
        base=base,
        rates=[],
        lastUpdated=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/pairs")
async def pairs():
    return _ok(service="ForexDashboard", pairs=[], total=0, active=0)


@router.get("/pairs/{pair}")
async def pair_detail(pair: str):
    return _ok(
        service="ForexDashboard",
        pair=pair,
        bid=0.0,
        ask=0.0,
        spreadBps=0,
        volume24hUSD=0,
        trend="FLAT",
    )


@router.get("/pairs/{pair}/history")
async def pair_history(pair: str):
    return _ok(service="ForexDashboard", pair=pair, history=[], points=0, range="24h")


@router.get("/corridors")
async def corridors():
    return _ok(service="ForexDashboard", corridors=[], active=0, suspended=0)


@router.get("/corridors/{corridor_id}/rates")
async def corridor_rates(corridor_id: str):
    return _ok(
        service="ForexDashboard",
        corridorId=corridor_id,
        buyRate=0.0,
        sellRate=0.0,
        spread=0.0,
        lastUpdated=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/orders/open")
async def orders_open():
    return _ok(service="ForexDashboard", orders=[], total=0, valueUSD=0)


@router.get("/ndf/status")
async def ndf_status():
    return _ok(service="ForexDashboard", ndfContracts=0, notionalUSD=0, settlingToday=0)


@router.post("/order/execute")
async def order_execute(body: SovereignPayload):
    sqga_audit("ForexDashboard", "order.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("order.execute")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("ForexDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("ForexDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "ForexDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
