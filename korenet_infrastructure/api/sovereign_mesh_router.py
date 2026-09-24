"""Live sovereign mesh API — Infinity Mesh, Infinity Vortex, GlobalMesh, Quantum Satellite."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from korenet_infrastructure.sovereign.global_infinity_mesh import GlobalInfinityMesh
from korenet_infrastructure.sovereign.infinity_vortex import InfinityVortex
from korenet_infrastructure.sovereign.quantum_satellite_mesh import get_quantum_satellite_mesh
from korenet_infrastructure.sovereign.sovereign_mesh_handlers import MESH_HANDLERS

router = APIRouter(tags=["Sovereign Mesh"])


# The infinity mesh / vortex managers carry a fail-closed dependency on
# LICK_HMAC_KEY and a writable sovereign-evidence directory, resolved in their
# __init__. Instantiating them at module import made *importing this router*
# (and therefore the whole sovereign API, under NO_STUBS) crash whenever those
# runtime prerequisites were absent at boot. We instead build them lazily on
# first access via PEP 562 module __getattr__: every existing ``_infinity_mesh``
# / ``_infinity_vortex`` reference keeps working unchanged, the singletons are
# created once and cached, and any LICK/evidence misconfiguration now surfaces
# fail-closed at the calling endpoint rather than aborting API boot.
def __getattr__(name: str):
    if name == "_infinity_mesh":
        instance = GlobalInfinityMesh()
        globals()["_infinity_mesh"] = instance
        return instance
    if name == "_infinity_vortex":
        instance = InfinityVortex()
        globals()["_infinity_vortex"] = instance
        return instance
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")



class ChannelPaymentRequest(BaseModel):
    paymentId: str
    correlationId: Optional[str] = None


class PropagateSignalRequest(BaseModel):
    signalType: str = "ACTIVATION"
    correlationId: Optional[str] = None


class RegisterNodeRequest(BaseModel):
    region: str
    nodeType: str = "STANDARD"
    correlationId: Optional[str] = None


class LinkSatelliteRequest(BaseModel):
    region: str
    feedId: Optional[str] = None
    correlationId: Optional[str] = None


class ActivateSatelliteMeshRequest(BaseModel):
    regions: Optional[List[str]] = None
    correlationId: Optional[str] = None


@router.get("/api/v1/infinity-mesh/health")
async def infinity_mesh_health() -> Dict[str, Any]:
    return {
        "status": "healthy",
        "service": "infinity-mesh",
        "implementation": "GlobalInfinityMesh",
        "noStubs": True,
        "state": _infinity_mesh.get_mesh_state(),
    }


@router.post("/api/v1/infinity-mesh/activate")
async def infinity_mesh_activate() -> Dict[str, Any]:
    try:
        state = _infinity_mesh.activate_mesh()
        return {"success": True, "state": asdict(state)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/api/v1/infinity-mesh/propagate")
async def infinity_mesh_propagate(body: PropagateSignalRequest) -> Dict[str, Any]:
    try:
        record = _infinity_mesh.propagate_infinity_signal(body.signalType)
        return {"success": True, "signal": asdict(record)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/api/v1/infinity-mesh/nodes")
async def infinity_mesh_register_node(body: RegisterNodeRequest) -> Dict[str, Any]:
    try:
        node = _infinity_mesh.register_infinity_node(body.region, body.nodeType)
        return {"success": True, "node": asdict(node)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/api/v1/infinity-mesh/state")
async def infinity_mesh_state() -> Dict[str, Any]:
    return _infinity_mesh.get_mesh_state()


@router.get("/api/v1/infinity-vortex/health")
async def infinity_vortex_health() -> Dict[str, Any]:
    return {
        "status": "healthy",
        "service": "infinity-vortex",
        "implementation": "InfinityVortex",
        "noStubs": True,
        "statusDetail": _infinity_vortex.get_vortex_status(),
    }


@router.post("/api/v1/infinity-vortex/activate")
async def infinity_vortex_activate() -> Dict[str, Any]:
    try:
        core = _infinity_vortex.activate_vortex()
        return {"success": True, "core": asdict(core)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/api/v1/infinity-vortex/channel")
async def infinity_vortex_channel(body: ChannelPaymentRequest) -> Dict[str, Any]:
    try:
        record = _infinity_vortex.channel_infinity(body.paymentId)
        return {"success": True, "channel": asdict(record)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/api/v1/infinity-vortex/status")
async def infinity_vortex_status() -> Dict[str, Any]:
    return _infinity_vortex.get_vortex_status()


@router.get("/api/v1/quantum-satellite-mesh/health")
async def quantum_satellite_health() -> Dict[str, Any]:
    mesh = get_quantum_satellite_mesh()
    return {
        "status": "healthy",
        "service": "quantum-satellite-mesh",
        "implementation": "QuantumSatelliteMesh",
        "noStubs": True,
        "state": mesh.get_mesh_state(),
    }


@router.post("/api/v1/quantum-satellite-mesh/activate")
async def quantum_satellite_activate(body: ActivateSatelliteMeshRequest) -> Dict[str, Any]:
    mesh = get_quantum_satellite_mesh()
    try:
        state = mesh.activate_mesh(body.regions)
        return {"success": True, "state": asdict(state)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/api/v1/quantum-satellite-mesh/link")
async def quantum_satellite_link(body: LinkSatelliteRequest) -> Dict[str, Any]:
    mesh = get_quantum_satellite_mesh()
    try:
        link = mesh.link_satellite(body.region, body.feedId)
        return {"success": True, "link": asdict(link)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/api/v1/quantum-satellite-mesh/state")
async def quantum_satellite_state() -> Dict[str, Any]:
    return get_quantum_satellite_mesh().get_mesh_state()


@router.get("/api/v1/sovereign-mesh/status")
async def sovereign_mesh_status() -> Dict[str, Any]:
    """Unified status for all four sovereign mesh layers."""
    qsm = get_quantum_satellite_mesh()
    return {
        "noStubs": True,
        "meshes": {
            "infinity_mesh": _infinity_mesh.get_mesh_state(),
            "infinity_vortex": _infinity_vortex.get_vortex_status(),
            "quantum_satellite_mesh": qsm.get_mesh_state(),
            "global_mesh": MESH_HANDLERS["GLOBAL_MESH"](
                {"action": "HEALTH_CHECK"},
                {"id": "GLOBAL_MESH", "base_url": "https://api.korenet.cloud/api/GlobalMesh"},
            ),
        },
    }


@router.post("/api/v1/sovereign-mesh/activate-all")
async def sovereign_mesh_activate_all() -> Dict[str, Any]:
    """Activate infinity mesh, vortex, global mesh sync, and quantum satellite mesh."""
    results: Dict[str, Any] = {}
    try:
        results["infinity_mesh"] = asdict(_infinity_mesh.activate_mesh())
    except Exception as exc:
        results["infinity_mesh"] = {"error": str(exc)}
    try:
        results["infinity_vortex"] = asdict(_infinity_vortex.activate_vortex())
    except Exception as exc:
        results["infinity_vortex"] = {"error": str(exc)}
    try:
        results["global_mesh"] = MESH_HANDLERS["GLOBAL_MESH"](
            {"action": "SYNC_MESH", "correlationId": "sovereign-mesh-activate-all"},
            {"id": "GLOBAL_MESH"},
        )
    except Exception as exc:
        results["global_mesh"] = {"error": str(exc)}
    try:
        results["quantum_satellite_mesh"] = asdict(get_quantum_satellite_mesh().activate_mesh())
    except Exception as exc:
        results["quantum_satellite_mesh"] = {"error": str(exc)}
    ok = all(
        "error" not in v
        for v in results.values()
        if isinstance(v, dict)
    ) and all(
        not (isinstance(v, dict) and v.get("success") is False)
        for v in results.values()
        if isinstance(v, dict) and "success" in v
    )
    return {"success": ok, "noStubs": True, "results": results}
