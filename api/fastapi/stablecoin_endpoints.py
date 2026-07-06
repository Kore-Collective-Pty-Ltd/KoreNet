"""Stablecoin & Tokenization Dashboard Endpoints — v7.7.7"""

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
    """Fail-closed: no live stablecoin / tokenization / mint-burn backend is wired,
    so the dashboard refuses to fabricate a successful state change. Money-
    creation (mint/burn), tokenization, LICK auth and GFO operations return 503
    until a real backend is connected - no simulated success, no fake txHash, no
    local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "stablecoin_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live stablecoin / tokenization backend "
                "(mint-burn engine + on-chain anchor). This endpoint will not "
                "fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/stablecoin", tags=["Stablecoin & Tokenization"])


@router.get("/health")
async def health():
    return _ok(service="StablecoinDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "StablecoinDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="StablecoinDashboard",
        stablecoinState="LIVE",
        totalSupply=0,
        collateralRatio=0.0,
        pegDeviation=0.0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="StablecoinDashboard",
        coins=[],
        totalMarketCapUSD=0,
        reservesCoveragePct=0.0,
        mintedToday=0,
        burnedToday=0,
    )


@router.get("/metrics")
async def metrics():
    # No collateral engine is wired: report 0.0 health rather than asserting a
    # fabricated 100% collateral health with no data.
    return _ok(
        service="StablecoinDashboard",
        mintRatePerHour=0,
        burnRatePerHour=0,
        avgPegDeviation=0.0,
        collateralHealth=0.0,
    )


@router.get("/coins")
async def coins():
    return _ok(service="StablecoinDashboard", coins=[], total=0)


@router.get("/coins/{symbol}")
async def coin_detail(symbol: str):
    return _ok(
        service="StablecoinDashboard",
        symbol=symbol,
        supply=0,
        collateral=None,
        pegTarget=1.0,
        currentPrice=1.0,
        state="LIVE",
    )


@router.get("/collateral/status")
async def collateral_status():
    return _ok(
        service="StablecoinDashboard",
        collateralAssets=[],
        totalValueUSD=0,
        coverageRatio=0.0,
        liquidationThreshold=0.0,
    )


@router.get("/tokenization/assets")
async def tokenization_assets():
    return _ok(
        service="StablecoinDashboard",
        tokenizedAssets=[],
        total=0,
        totalValueUSD=0,
        assetClasses=["RWA", "Bonds", "Commodities", "IP"],
    )


@router.get("/tokenization/assets/{token_id}")
async def tokenized_asset(token_id: str):
    return _ok(
        service="StablecoinDashboard",
        tokenId=token_id,
        assetClass=None,
        valueUSD=0,
        state="LIVE",
        contractAddress=None,
    )


@router.get("/moneysupply/status")
async def moneysupply_status():
    return _ok(
        service="StablecoinDashboard",
        m1=0,
        m2=0,
        m3=0,
        totalSupplyUSD=0,
        circulatingUSD=0,
    )


@router.get("/defi/stats")
async def defi_stats():
    return _ok(
        service="StablecoinDashboard",
        tvlUSD=0,
        protocolsIntegrated=0,
        yieldFarmsActive=0,
        liquidityPoolsActive=0,
    )


@router.post("/mint")
async def mint(body: SovereignPayload):
    sqga_audit("Stablecoin", "stablecoin.mint", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("stablecoin.mint")


@router.post("/burn")
async def burn(body: SovereignPayload):
    sqga_audit("Stablecoin", "stablecoin.burn", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("stablecoin.burn")


@router.post("/token/create")
async def token_create(body: SovereignPayload):
    sqga_audit("Stablecoin", "token.create", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("token.create")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("Stablecoin", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("Stablecoin", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "Stablecoin", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
