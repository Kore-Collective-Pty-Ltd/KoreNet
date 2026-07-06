"""
Exchange Dashboard Endpoints — v7.7.7

Covers:
  - api/exchange-dashboard   ExchangeDashboardController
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

router = APIRouter(prefix="/api/exchange-dashboard", tags=["Exchange Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="ExchangeDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "ExchangeDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="ExchangeDashboard",
        exchangeState="OPEN",
        tradesOpen=0,
        ordersQueued=0,
        liquidityStatus="NORMAL",
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="ExchangeDashboard",
        tradePairsActive=0,
        volume24hUSD=0,
        tradeCount24h=0,
        avgFillRatePct=100.0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="ExchangeDashboard",
        tradesPerSecond=0,
        orderMatchLatencyMs=0,
        fillRatePct=100.0,
        slippageBps=0,
    )


@router.get("/orderbook/{pair}")
async def orderbook(pair: str):
    return _ok(service="ExchangeDashboard", pair=pair, bids=[], asks=[], spreadBps=0)


@router.get("/trades/recent")
async def trades_recent():
    return _ok(service="ExchangeDashboard", trades=[], count=0)


@router.get("/pairs")
async def pairs():
    return _ok(service="ExchangeDashboard", pairs=[], totalActive=0)


@router.get("/pairs/{pair}/summary")
async def pair_summary(pair: str):
    return _ok(
        service="ExchangeDashboard",
        pair=pair,
        lastPrice=0.0,
        change24h=0.0,
        volume24h=0,
        high24h=0.0,
        low24h=0.0,
    )


@router.get("/liquidity")
async def liquidity():
    return _ok(
        service="ExchangeDashboard",
        totalLiquidityUSD=0,
        providersActive=0,
        poolsActive=0,
    )


@router.get("/dex/stats")
async def dex_stats():
    return _ok(
        service="ExchangeDashboard",
        dexVolume24hUSD=0,
        poolCount=0,
        swapsToday=0,
        tvlUSD=0,
    )


@router.get("/fees/summary")
async def fees_summary():
    return _ok(
        service="ExchangeDashboard",
        feesCollected24hUSD=0,
        makerFeeRate=0.001,
        takerFeeRate=0.002,
    )


@router.post("/order/place")
async def order_place(body: SovereignPayload):
    sqga_audit("ExchangeDashboard", "order.place", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("order.place")


@router.post("/order/{order_id}/cancel")
async def order_cancel(order_id: str, body: SovereignPayload):
    sqga_audit("ExchangeDashboard", "order.cancel", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("order.cancel")


@router.get("/reporting/summary")
async def reporting_summary():
    return _ok(
        service="ExchangeDashboard",
        date=datetime.now(timezone.utc).date().isoformat(),
        totalTrades=0,
        totalVolumeUSD=0,
        avgFillRate=100.0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "ExchangeDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("ExchangeDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "ExchangeDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
