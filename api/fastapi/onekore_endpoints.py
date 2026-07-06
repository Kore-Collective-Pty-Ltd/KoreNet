"""OnekKore / One-KoreNet Dashboard Endpoints — v7.7.7"""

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
    """Fail-closed: no live One-KoreNet backend (network fabric + sovereign layer
    registry + GFO/LICK) is wired, so the unified dashboard refuses to fabricate a
    successful network connect, LICK auth or GFO execution. These return 503 until
    a real backend is connected - no simulated success."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "onekore_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live One-KoreNet backend. This endpoint "
                "will not fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/onekore", tags=["OneKore"])


@router.get("/health")
async def health():
    return _ok(service="OneKore", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "OneKore"}


@router.get("/status")
async def status():
    return _ok(
        service="OneKore",
        oneKoreState="UNKNOWN",
        networksConnected=0,
        sovereignLayersActive=0,
        unificationScore=None,
        backendWired=False,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="OneKore",
        mission="SOVEREIGN_GLOBAL_FINANCE",
        layers=["L3-Connectivity", "L4-Settlement", "L5-Governance"],
        ecosystemNodes=0,
        corridorsActive=0,
        entitiesOnboarded=0,
    )


@router.get("/metrics")
async def metrics():
    # uptime / sovereignScore unknown with no backend (not fabricated 100.0).
    return _ok(
        service="OneKore",
        transactionsToday=0,
        valueSettledUSD=0,
        uptime=None,
        sovereignScore=None,
        backendWired=False,
    )


@router.get("/networks")
async def networks():
    return _ok(service="OneKore", networks=[], total=0, live=0, syncing=0)


@router.get("/networks/{network_id}")
async def network_detail(network_id: str):
    return _ok(
        service="OneKore",
        networkId=network_id,
        found=False,
        type=None,
        state="UNKNOWN",
        nodes=0,
        tps=0,
        backendWired=False,
    )


@router.get("/sovereign/layers")
async def sovereign_layers():
    return _ok(service="OneKore", layers=[], active=0, total=0)


@router.get("/corridors/global")
async def corridors_global():
    return _ok(service="OneKore", corridors=[], active=0, countries=0, regions=0)


@router.get("/participants")
async def participants():
    return _ok(service="OneKore", participants=[], total=0, active=0, institutions=0)


@router.get("/one-dashboard/status")
async def one_dashboard_status():
    return _ok(
        service="OneKore",
        dashboardState="UNKNOWN",
        widgetsActive=0,
        realTimeFeeds=0,
        lastRefreshAt=None,
        backendWired=False,
    )


@router.get("/universal/bridges")
async def universal_bridges():
    return _ok(service="OneKore", bridges=[], active=0, chainsConnected=0, tvlUSD=0)


@router.get("/omniversal/status")
async def omniversal_status():
    return _ok(
        service="OneKore",
        omniversalState="UNKNOWN",
        dimensionsConnected=["Physical", "Digital", "Sovereign", "Quantum"],
        integrationScore=None,
        backendWired=False,
    )


@router.get("/celestial/cqo")
async def celestial_cqo():
    return _ok(
        service="OneKore",
        cqoState="UNKNOWN",
        quantumOrchestrations=0,
        celestialNodes=0,
        coherenceScore=None,
        backendWired=False,
    )


@router.get("/passport/omega")
async def passport_omega():
    # A passport-state endpoint must not claim VALID with no verification backend.
    return _ok(
        service="OneKore",
        omegaPassportState="UNKNOWN",
        passportsIssued=0,
        verifiedJurisdictions=0,
        omegaLevel="INFINITY_OMEGA777",
        backendWired=False,
    )


@router.post("/network/connect")
async def network_connect(body: SovereignPayload):
    sqga_audit("Onekore", "onekore.network.connect", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("onekore.network.connect")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "Onekore", "onekore.lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("onekore.lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("Onekore", "onekore.gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("onekore.gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "Onekore", "onekore.cross_integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("onekore.cross_integration.sync")
