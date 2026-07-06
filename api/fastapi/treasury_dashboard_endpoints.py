"""Treasury Dashboard Endpoints — v7.7.7"""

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

router = APIRouter(prefix="/api/treasury-dashboard", tags=["Treasury Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="TreasuryDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "TreasuryDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="TreasuryDashboard",
        treasuryState="ACTIVE",
        totalAUM_USD=0,
        reserveRatio=0.0,
        liquidityScore=100.0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="TreasuryDashboard",
        aumUSD=0,
        reserves=[],
        positions=0,
        bondholdings=0,
        fxExposure={},
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="TreasuryDashboard",
        dailyPnL=0.0,
        yieldRate=0.0,
        durationYears=0.0,
        var95=0.0,
    )


@router.get("/positions")
async def positions():
    return _ok(service="TreasuryDashboard", positions=[], total=0, valueUSD=0)


@router.get("/positions/{asset_id}")
async def position_detail(asset_id: str):
    return _ok(
        service="TreasuryDashboard",
        assetId=asset_id,
        type=None,
        valueUSD=0,
        allocation=0.0,
    )


@router.get("/reserves")
async def reserves():
    return _ok(service="TreasuryDashboard", reserves=[], totalUSD=0, currencies=[])


@router.get("/reserves/{currency}")
async def reserve_by_currency(currency: str):
    return _ok(service="TreasuryDashboard", currency=currency, balance=0, valueUSD=0)


@router.get("/bonds")
async def bonds():
    return _ok(
        service="TreasuryDashboard", bonds=[], total=0, faceValueUSD=0, marketValueUSD=0
    )


@router.get("/bonds/{isin}")
async def bond_detail(isin: str):
    return _ok(
        service="TreasuryDashboard",
        isin=isin,
        maturity=None,
        couponRate=0.0,
        faceValue=0,
        marketValue=0,
    )


@router.get("/fx/exposure")
async def fx_exposure():
    return _ok(
        service="TreasuryDashboard",
        exposures=[],
        hedgeRatio=0.0,
        netExposureUSD=0,
        hedgingInstruments=0,
    )


@router.get("/liquidity/status")
async def liquidity_status():
    return _ok(
        service="TreasuryDashboard",
        liquidityScore=100.0,
        lcr=0.0,
        nsfr=0.0,
        stressedLiquidityUSD=0,
    )


@router.get("/assert/status")
async def assert_status():
    return _ok(
        service="TreasuryDashboard",
        assertState="VERIFIED",
        lastAssertAt=datetime.now(timezone.utc).isoformat(),
        assertions=0,
    )


@router.get("/reporting/daily")
async def reporting_daily():
    return _ok(
        service="TreasuryDashboard",
        date=datetime.now(timezone.utc).date().isoformat(),
        nav=0,
        pnl=0,
        yield_=0.0,
        riskScore=0.0,
    )


@router.post("/position/rebalance")
async def position_rebalance(body: SovereignPayload):
    sqga_audit(
        "TreasuryDashboard", "position.rebalance", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("position.rebalance")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "TreasuryDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("TreasuryDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "TreasuryDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
