"""
KoreHQ Endpoints — v7.7.7

Covers:
  - api/korehq   KoreHQController  (Sovereign platform command nexus)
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
    """Fail-closed: no live KoreHQ command backend (fleet controller + sovereign
    stack health + GFO/LICK) is wired, so the command nexus refuses to fabricate
    a successful broadcast, mission update, LICK auth or GFO execution. These
    return 503 until a real backend is connected - no simulated success."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "korehq_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live KoreHQ command backend. This "
                "endpoint will not fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/korehq", tags=["KoreHQ"])


@router.get("/health")
async def health():
    return _ok(service="KoreHQ", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "KoreHQ"}


@router.get("/status")
async def status():
    # No command backend wired: do not assert operationsLive/GREEN mission.
    return _ok(
        service="KoreHQ",
        hqState="UNKNOWN",
        operationsLive=None,
        agentsConnected=0,
        missionStatus="UNKNOWN",
        backendWired=False,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="KoreHQ",
        sovereignStack="KORENET_V7",
        layer3="UNKNOWN",
        layer4="UNKNOWN",
        totalServices=0,
        totalAgents=0,
        globalCoverage=None,
        backendWired=False,
    )


@router.get("/metrics")
async def metrics():
    # uptime / sovereignScore are unknown (not a fabricated 99.999% / 100.0).
    return _ok(
        service="KoreHQ",
        uptime=None,
        requestsPerSecond=0,
        globalLatencyMs=None,
        sovereignScore=None,
        backendWired=False,
    )


@router.get("/mission/status")
async def mission_status():
    return _ok(
        service="KoreHQ",
        missionState="UNKNOWN",
        objectivesComplete=0,
        objectivesPending=0,
        threatLevel="UNKNOWN",
        backendWired=False,
    )


@router.get("/agents/fleet")
async def agents_fleet():
    return _ok(service="KoreHQ", agents=[], totalDeployed=0, online=0, offline=0)


@router.get("/agents/{agent_id}/status")
async def agent_status(agent_id: str):
    # No fleet backend: honestly report unknown/not-found rather than ONLINE.
    return _ok(
        service="KoreHQ",
        agentId=agent_id,
        found=False,
        state="UNKNOWN",
        lastPing=None,
        backendWired=False,
    )


@router.get("/sovereign/stack")
async def sovereign_stack():
    # Subsystem health is unverified with no backend probe (not all-ACTIVE).
    return _ok(
        service="KoreHQ",
        satoshi="UNKNOWN",
        lick="UNKNOWN",
        uv="UNKNOWN",
        gfo="UNKNOWN",
        quest="UNKNOWN",
        kip="UNKNOWN",
        gbcc="UNKNOWN",
        sentinel="UNKNOWN",
        backendWired=False,
    )


@router.get("/one-korenet/status")
async def one_korenet_status():
    return _ok(
        service="KoreHQ",
        oneKorenetState="UNKNOWN",
        modulesIntegrated=0,
        crossModuleSynced=None,
        backendWired=False,
    )


@router.get("/celestial/cqo")
async def celestial_cqo():
    return _ok(
        service="KoreHQ",
        cqoState="UNKNOWN",
        quantumEntangled=None,
        celestialNodes=0,
        backendWired=False,
    )


@router.get("/quantum/handshake")
async def quantum_handshake():
    # A handshake endpoint must not claim keyExchangeValid=True with no exchange.
    return _ok(
        service="KoreHQ",
        quantumState="UNKNOWN",
        keyExchangeValid=None,
        resistanceLevel=None,
        backendWired=False,
    )


@router.get("/global/corridors")
async def global_corridors():
    return _ok(
        service="KoreHQ", corridors=[], totalActive=0, regions=[], countriesCovered=0
    )


@router.get("/reporting/executive")
async def reporting_executive():
    return _ok(
        service="KoreHQ",
        generatedAt=datetime.now(timezone.utc).isoformat(),
        sovereignStatus="UNKNOWN",
        kpisMet=None,
        riskLevel="UNKNOWN",
        backendWired=False,
    )


@router.post("/command/broadcast")
async def command_broadcast(body: SovereignPayload):
    sqga_audit("Korehq", "korehq.command.broadcast", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("korehq.command.broadcast")


@router.post("/mission/update")
async def mission_update(body: SovereignPayload):
    sqga_audit("Korehq", "korehq.mission.update", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("korehq.mission.update")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit("Korehq", "korehq.lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("korehq.lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("Korehq", "korehq.gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("korehq.gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "Korehq", "korehq.cross_integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("korehq.cross_integration.sync")
