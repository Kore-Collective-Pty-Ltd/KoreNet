"""
DEX Dashboard Endpoints — v7.7.7

Covers:
  - api/dex   DEXController  (Decentralised Exchange)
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

router = APIRouter(prefix="/api/dex", tags=["DEX Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="DEX", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "DEX"}


@router.get("/status")
async def status():
    return _ok(service="DEX", dexState="ACTIVE", poolsActive=0, swapsToday=0, tvlUSD=0)


@router.get("/overview")
async def overview():
    return _ok(
        service="DEX",
        totalPools=0,
        tvlUSD=0,
        volume24hUSD=0,
        fees24hUSD=0,
        uniqueTraders24h=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="DEX",
        swapsPerSecond=0,
        avgSlippageBps=0,
        avgGasUSD=0,
        fillSuccessRate=100.0,
    )


@router.get("/pools")
async def pools():
    return _ok(service="DEX", pools=[], totalActive=0, totalTvlUSD=0)


@router.get("/pools/{pool_id}")
async def pool_detail(pool_id: str):
    return _ok(
        service="DEX", poolId=pool_id, tokenA=None, tokenB=None, tvlUSD=0, apy=0.0
    )


@router.post("/pool/create")
async def pool_create(body: SovereignPayload):
    sqga_audit("DexDashboard", "pool.create", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("pool.create")


@router.post("/swap/execute")
async def swap_execute(body: SovereignPayload):
    sqga_audit("DexDashboard", "swap.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("swap.execute")


@router.get("/swap/quote")
async def swap_quote():
    return _ok(service="DEX", amountIn=0, amountOut=0, priceImpactPct=0.0, route=[])


@router.post("/liquidity/add")
async def liquidity_add(body: SovereignPayload):
    sqga_audit("DexDashboard", "liquidity.add", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("liquidity.add")


@router.post("/liquidity/remove")
async def liquidity_remove(body: SovereignPayload):
    sqga_audit("DexDashboard", "liquidity.remove", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("liquidity.remove")


@router.get("/tokens")
async def tokens():
    return _ok(service="DEX", tokens=[], totalListed=0)


@router.get("/tokens/{symbol}/price")
async def token_price(symbol: str):
    return _ok(
        service="DEX", symbol=symbol, priceUSD=0.0, change24h=0.0, volume24hUSD=0
    )


@router.get("/atomic-swap/status")
async def atomic_swap_status():
    return _ok(
        service="DEX", atomicSwapsActive=0, bridgedPairs=0, crossChainVolume24hUSD=0
    )


@router.post("/atomic-swap/initiate")
async def atomic_swap_initiate(body: SovereignPayload):
    sqga_audit(
        "DexDashboard", "atomic-swap.initiate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("atomic-swap.initiate")


@router.get("/flash-loan/stats")
async def flash_loan_stats():
    return _ok(service="DEX", flashLoansToday=0, totalVolumeUSD=0, feeCollectedUSD=0)


@router.get("/reporting/summary")
async def reporting_summary():
    return _ok(
        service="DEX",
        date=datetime.now(timezone.utc).date().isoformat(),
        swaps=0,
        tvlUSD=0,
        volume24hUSD=0,
        uniqueTraders=0,
    )


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("DexDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("DexDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "DexDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
