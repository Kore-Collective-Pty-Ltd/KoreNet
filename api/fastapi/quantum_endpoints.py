"""Quantum / KoreQuantum Dashboard Endpoints — v7.7.7"""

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
    """Fail-closed: no live KoreQuantum backend (PQC handshake engine + key
    rotation + QKD mesh) is wired, so the dashboard refuses to fabricate a
    successful handshake, key rotation, LICK auth or GFO execution. These return
    503 until a real backend is connected - no simulated success."""
    raise HTTPException(
        status_code=503,
        detail={
            "error": "quantum_backend_not_wired",
            "operation": operation,
            "message": (
                f"{operation} requires a live KoreQuantum backend (PQC handshake "
                "engine). This endpoint will not fabricate success (fail-closed)."
            ),
        },
    )


from sqga_audit import sqga_audit

router = APIRouter(prefix="/api/quantum", tags=["Quantum"])


@router.get("/health")
async def health():
    return _ok(service="KoreQuantum", state="LIVE")


@router.get("/readiness")
async def readiness():
    return {"ready": True, "service": "KoreQuantum"}


@router.get("/status")
async def status():
    # No PQC backend probe: do not assert ENTANGLED / ACTIVE live state.
    return _ok(
        service="KoreQuantum",
        quantumState="UNKNOWN",
        postQuantumCrypto="UNKNOWN",
        handshakeLatencyMs=None,
        quantumResistance="KYBER1024+DILITHIUM5",
        backendWired=False,
    )


@router.get("/overview")
async def overview():
    return _ok(
        service="KoreQuantum",
        quantumNodes=0,
        entanglementPairs=0,
        keyExchangesPerHour=0,
        quantumScore=None,
        backendWired=False,
    )


@router.get("/metrics")
async def metrics():
    return _ok(
        service="KoreQuantum",
        handshakesToday=0,
        avgLatencyMs=None,
        pqcOperations=0,
        coherenceScore=None,
        backendWired=False,
    )


@router.get("/handshake/status")
async def handshake_status():
    # A handshake status must not claim ESTABLISHED with no session.
    return _ok(
        service="KoreQuantum",
        handshakeState="UNKNOWN",
        protocol="KYBER1024",
        lastHandshakeAt=None,
        sessionKeys=0,
        backendWired=False,
    )


@router.get("/nodes")
async def nodes():
    return _ok(service="KoreQuantum", nodes=[], total=0, entangled=0, isolated=0)


@router.get("/nodes/{node_id}")
async def node_detail(node_id: str):
    return _ok(
        service="KoreQuantum",
        nodeId=node_id,
        found=False,
        state="UNKNOWN",
        qubitCount=0,
        coherenceTime=None,
        backendWired=False,
    )


@router.get("/keys/status")
async def keys_status():
    return _ok(
        service="KoreQuantum",
        keysActive=0,
        keysExpiring=0,
        keyRotationPolicy="30d",
        pqcAlgorithm="KYBER1024",
    )


@router.get("/satellite/mesh")
async def satellite_mesh():
    return _ok(
        service="KoreQuantum",
        satelliteNodes=0,
        meshState="UNKNOWN",
        qkdEnabled=None,
        quantumChannels=0,
        backendWired=False,
    )


@router.get("/cqo/status")
async def cqo_status():
    return _ok(
        service="KoreQuantum",
        cqoState="UNKNOWN",
        celestialOrchestrations=0,
        quantumJobsQueued=0,
        backendWired=False,
    )


@router.get("/architecture/summary")
async def architecture_summary():
    # layers/algorithms are a design spec (kept); postQuantumReady is an
    # unverified live claim with no backend -> None.
    return _ok(
        service="KoreQuantum",
        layers=["QKD", "PQC", "QuantumMesh", "CelestialOrchestration"],
        algorithms=["KYBER1024", "DILITHIUM5", "SPHINCS+", "FALCON"],
        postQuantumReady=None,
        backendWired=False,
    )


@router.post("/handshake/initiate")
async def handshake_initiate(body: SovereignPayload):
    sqga_audit(
        "Quantum", "quantum.handshake.initiate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("quantum.handshake.initiate")


@router.post("/key/rotate")
async def key_rotate(body: SovereignPayload):
    sqga_audit("Quantum", "quantum.key.rotate", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("quantum.key.rotate")


@router.post("/lick/authenticate")
async def lick_authenticate(body: SovereignPayload):
    sqga_audit(
        "Quantum", "quantum.lick.authenticate", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("quantum.lick.authenticate")


@router.post("/gfo/execute")
async def gfo_execute(body: SovereignPayload):
    sqga_audit("Quantum", "quantum.gfo.execute", None, "REFUSED_BACKEND_NOT_WIRED")
    _backend_required("quantum.gfo.execute")


@router.post("/cross-integration/sync")
async def cross_integration_sync(body: SovereignPayload):
    sqga_audit(
        "Quantum", "quantum.cross_integration.sync", None, "REFUSED_BACKEND_NOT_WIRED"
    )
    _backend_required("quantum.cross_integration.sync")
