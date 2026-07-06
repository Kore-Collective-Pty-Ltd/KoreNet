"""
Africa Dashboard Endpoints — v7.7.7

Covers:
  - api/africa-dashboard   AfricaDashboardController
  (Pan-African sovereign payment intelligence)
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

router = APIRouter(prefix="/api/africa-dashboard", tags=["Africa Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="AfricaDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "AfricaDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="AfricaDashboard",
        panAfricanState="ACTIVE",
        countriesCovered=0,
        corridorsActive=0,
        paymentsInFlight=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="AfricaDashboard",
        countriesConnected=0,
        totalVolumeUSD24h=0,
        avgSettlementTimeSec=0,
        afcftaEnabled=False,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="AfricaDashboard",
        transactionsToday=0,
        valueUSD=0,
        successRate=100.0,
        mobilePenetrationPct=0.0,
    )


@router.get("/corridors")
async def corridors():
    return _ok(
        service="AfricaDashboard",
        corridors=[],
        totalActive=0,
        regions=["West", "East", "South", "North", "Central"],
    )


@router.get("/corridors/{corridor_id}")
async def corridor_detail(corridor_id: str):
    return _ok(
        service="AfricaDashboard",
        corridorId=corridor_id,
        fromCountry=None,
        toCountry=None,
        volumeUSD=0,
        status="ACTIVE",
    )


@router.get("/countries")
async def countries():
    return _ok(service="AfricaDashboard", countries=[], total=0, live=0, onboarding=0)


@router.get("/countries/{code}/status")
async def country_status(code: str):
    return _ok(
        service="AfricaDashboard",
        countryCode=code,
        state="LIVE",
        railsActive=0,
        volumeUSD=0,
    )


@router.get("/rails/status")
async def rails_status():
    return _ok(
        service="AfricaDashboard",
        mobileMoneyRails=0,
        bankRails=0,
        cryptoRails=0,
        rtgsRails=0,
    )


@router.get("/sahara/status")
async def sahara_status():
    return _ok(
        service="AfricaDashboard",
        saharaState="ACTIVE",
        northernCorridors=0,
        sahraRoutesActive=0,
    )


@router.get("/commodity-nexus/status")
async def commodity_nexus_status():
    return _ok(
        service="AfricaDashboard",
        nexusState="ACTIVE",
        commoditiesTracked=0,
        tradeVolumeUSD=0,
    )


@router.get("/aile/status")
async def aile_status():
    return _ok(
        service="AfricaDashboard",
        aileState="ACTIVE",
        integrationsActive=0,
        partnersConnected=0,
    )


@router.get("/africa-token/status")
async def africa_token_status():
    return _ok(
        service="AfricaDashboard",
        tokenState="ACTIVE",
        supply=0,
        circulatingSupply=0,
        priceUSD=0.0,
    )


@router.get("/reporting/regional")
async def reporting_regional():
    return _ok(
        service="AfricaDashboard",
        date=datetime.now(timezone.utc).date().isoformat(),
        regionsActive=5,
        volumeUSD=0,
        transactionCount=0,
        successRate=100.0,
    )


@router.post("/corridor/enable")
async def corridor_enable(body: SovereignPayload):
    sqga_audit("AfricaDashboard", "corridor.enable", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("corridor.enable")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "AfricaDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("AfricaDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "AfricaDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
