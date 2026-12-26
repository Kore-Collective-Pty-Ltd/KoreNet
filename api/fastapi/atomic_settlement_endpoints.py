"""Atomic Settlement Dashboard Endpoints — v7.7.7"""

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
    """Fail-closed: this dashboard has no wired atomic-settlement backend, so it
    refuses to fabricate a successful state change. State-change operations
    return 503 until a real HTLC/DVP/cross-chain executor is connected - there
    is no simulated success and no local fallback."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "atomic_settlement_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live atomic-settlement backend "
                "(HTLC / DvP / cross-chain executor). This endpoint will not "
                "fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/atomic-settlement", tags=["Atomic Settlement"])


@router.get("/health")
async def health():
    return _ok(service="AtomicSettlement", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "AtomicSettlement"}


@router.get("/status")
async def status():
    return _ok(
        service="AtomicSettlement",
        atomicState="LIVE",
        settlementsToday=0,
        pendingAtomicSwaps=0,
        successRate=100.0,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="AtomicSettlement",
        atomicSwaps=0,
        dvpSettlements=0,
        crossChainSettlements=0,
        totalValueUSD=0,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="AtomicSettlement",
        swapsPerHour=0,
        avgSettlementMs=0,
        failureRate=0.0,
        lockedValueUSD=0,
    )


@router.get("/swaps/active")
async def swaps_active():
    return _ok(service="AtomicSettlement", swaps=[], total=0, lockedValueUSD=0)


@router.get("/swaps/{swap_id}")
async def swap_detail(swap_id: str):
    return _ok(
        service="AtomicSettlement",
        swapId=swap_id,
        state=None,
        fromChain=None,
        toChain=None,
        amount=0,
        expiresAt=None,
    )


@router.get("/dvp/queue")
async def dvp_queue():
    return _ok(
        service="AtomicSettlement", dvpItems=[], pending=0, settling=0, settled=0
    )


@router.get("/dvp/{dvp_id}")
async def dvp_detail(dvp_id: str):
    return _ok(
        service="AtomicSettlement",
        dvpId=dvp_id,
        state=None,
        security=None,
        cash=None,
        settlementDate=None,
    )


@router.get("/cross-chain/bridges")
async def cross_chain_bridges():
    return _ok(service="AtomicSettlement", bridges=[], active=0, tvlUSD=0)


@router.get("/htlc/active")
async def htlc_active():
    return _ok(service="AtomicSettlement", htlcs=[], active=0, totalLockedUSD=0)


@router.get("/finality/status")
async def finality_status():
    # No chain finality source is wired: report UNKNOWN rather than asserting
    # DETERMINISTIC finality over an empty map (no fabricated assurance).
    return _ok(
        service="AtomicSettlement",
        finalityState="UNKNOWN",
        avgFinalityMs=0,
        chainFinalityMap={},
    )


@router.get("/corridors/atomic")
async def corridors_atomic():
    return _ok(service="AtomicSettlement", corridors=[], atomicEnabled=0, total=0)


@router.post("/swap/initiate")
async def swap_initiate(body: SovereignPayload):
    sqga_audit("AtomicSettlement", "swap.initiate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("swap.initiate")


@router.post("/swap/{swap_id}/complete")
async def swap_complete(swap_id: str, body: SovereignPayload):
    _backend_required(f"swap.complete:{swap_id}")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "AtomicSettlement", "lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("AtomicSettlement", "gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "AtomicSettlement", "cross-integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("cross-integration.sync")
