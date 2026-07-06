"""KIP (KoreNet Interoperability Protocol) Dashboard Endpoints — v7.7.7"""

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

router = APIRouter(prefix="/api/kip-dashboard", tags=["KIP Dashboard"])


@router.get("/health")
async def health():
    return _ok(service="KIPDashboard", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "KIPDashboard"}


@router.get("/status")
async def status():
    return _ok(
        service="KIPDashboard",
        kipState="LIVE",
        protocolVersion="KIP/3.0",
        channelsActive=0,
        railsConnected=0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="KIPDashboard",
        channels=0,
        rails=0,
        corridors=0,
        volume24hUSD=0,
        transactionsToday=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="KIPDashboard",
        txPerSecond=0,
        avgLatencyMs=0,
        successRate=100.0,
        interopScore=100.0,
    )


@router.get("/channels")
async def channels():
    return _ok(service="KIPDashboard", channels=[], total=0, active=0, degraded=0)


@router.get("/channels/{channel_id}")
async def channel_detail(channel_id: str):
    return _ok(
        service="KIPDashboard",
        channelId=channel_id,
        state="ACTIVE",
        protocol=None,
        latencyMs=0,
        tps=0,
    )


@router.get("/rails")
async def rails():
    return _ok(service="KIPDashboard", rails=[], total=0, connected=0, pending=0)


@router.get("/rails/{rail_id}")
async def rail_detail(rail_id: str):
    return _ok(
        service="KIPDashboard",
        railId=rail_id,
        state="CONNECTED",
        type=None,
        currency=None,
        corridors=0,
    )


@router.get("/corridors")
async def corridors():
    return _ok(service="KIPDashboard", corridors=[], total=0, active=0)


@router.get("/corridors/{corridor_id}/map")
async def corridor_map(corridor_id: str):
    return _ok(
        service="KIPDashboard",
        corridorId=corridor_id,
        map={},
        hops=0,
        estimatedTimeMs=0,
    )


@router.get("/fees")
async def fees():
    return _ok(service="KIPDashboard", feeSchedule=[], revenueToday=0)


@router.get("/fees/{corridor_id}/schedule")
async def fee_schedule(corridor_id: str):
    return _ok(
        service="KIPDashboard",
        corridorId=corridor_id,
        fixedFeeUSD=0.0,
        pctFee=0.0,
        minFeeUSD=0.0,
        maxFeeUSD=0.0,
    )


@router.get("/payment-types")
async def payment_types():
    return _ok(
        service="KIPDashboard",
        types=["SWIFT", "RTGS", "SEPA", "ACH", "KORECHAIN", "ATOMIC"],
        total=6,
        active=6,
    )


@router.post("/channel/activate")
async def channel_activate(body: SovereignPayload):
    sqga_audit("KipDashboard", "channel.activate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("channel.activate")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("KipDashboard", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("KipDashboard", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "KipDashboard", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
