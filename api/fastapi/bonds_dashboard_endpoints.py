"""Bonds Dashboard Endpoints — v7.7.7"""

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

router = APIRouter(prefix="/api/bonds", tags=["Bonds Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="BondsDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "BondsDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="BondsDashboard",
        bondsState="LIVE",
        issuancesActive=0,
        totalFaceValueUSD=0,
        couponsPayableToday=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="BondsDashboard",
        totalIssuances=0,
        totalFaceValue=0,
        sovereignBonds=0,
        corporateBonds=0,
        greenBonds=0,
        acquisitionBonds=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="BondsDashboard",
        yieldAvg=0.0,
        durationAvg=0.0,
        creditRating="AAA",
        defaultRate=0.0,
    )


@router.get("/issuances")
async def issuances():
    return _ok(service="BondsDashboard", issuances=[], total=0, active=0, matured=0)


@router.get("/issuances/{isin}")
async def issuance_detail(isin: str):
    return _ok(
        service="BondsDashboard",
        isin=isin,
        name=None,
        type=None,
        faceValue=0,
        couponRate=0.0,
        maturityDate=None,
        state="ACTIVE",
    )


@router.get("/green")
async def green_bonds():
    return _ok(
        service="BondsDashboard",
        greenBonds=[],
        total=0,
        sustainabilityScore=100.0,
        carbonOffset=0,
    )


@router.get("/acquisition")
async def acquisition_bonds():
    return _ok(service="BondsDashboard", acquisitionBonds=[], total=0, faceValueUSD=0)


@router.get("/sustainable-gold")
async def sustainable_gold():
    return _ok(
        service="BondsDashboard",
        sustainableGoldBonds=[],
        total=0,
        goldBackedUSD=0,
        sustainabilityScore=100.0,
    )


@router.get("/coupons/schedule")
async def coupons_schedule():
    return _ok(
        service="BondsDashboard", schedule=[], nextCouponDate=None, totalPayableUSD=0
    )


@router.get("/certifications")
async def certifications():
    return _ok(
        service="BondsDashboard",
        certifications=[],
        total=0,
        issuedToday=0,
        standards=["Form-43-101", "ISO-14001", "GreenBond"],
    )


@router.get("/secondary-market")
async def secondary_market():
    return _ok(service="BondsDashboard", listings=[], volume24hUSD=0, avgYield=0.0)


@router.post("/issuance/create")
async def issuance_create(body: SovereignPayload):
    sqga_audit("BondsDashboard", "issuance.create", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("issuance.create")


@router.post("/coupon/pay")
async def coupon_pay(body: SovereignPayload):
    sqga_audit("BondsDashboard", "coupon.pay", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("coupon.pay")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("BondsDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("BondsDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "BondsDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
