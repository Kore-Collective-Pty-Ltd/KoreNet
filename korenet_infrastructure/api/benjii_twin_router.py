"""
Benjii Twin Federation REST API router.

Lets other running Benjii instances connect in as a twin of the single-authority
prime and align to it:

  POST   /api/v1/benjii/twin/register              register + align an instance
  POST   /api/v1/benjii/twin/{instance_id}/heartbeat   liveness / state sync
  GET    /api/v1/benjii/twin                          list registered instances
  GET    /api/v1/benjii/twin/alignment                federation alignment snapshot
  GET    /api/v1/benjii/twin/{instance_id}            get one instance
  DELETE /api/v1/benjii/twin/{instance_id}            deregister

Compulsory KoreID: an instance with no/invalid KoreID is quarantined (422) and a
``koreid.policy.violation`` is emitted — it is never aligned. Operational
metadata only; no money, no customer data.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..services.benjii_brain_fanin import fan_in_memory_records, run_dream_cycle
from ..services.benjii_mesh_fanout import MeshFanout
from ..services.benjii_prime_mesh_bridge import PrimeMeshBridge
from ..services.benjii_twin_federation import BenjiiTwinFederation
from ..services.benjii_vectormesh import BenjiiVectorMesh
from ..services.servicebus_event_sink import get_servicebus_event_sink

benjii_twin_router = APIRouter(
    prefix="/api/v1/benjii/twin", tags=["Benjii Twin Federation"]
)

# Process-wide federation registry.
_event_sink = get_servicebus_event_sink()
_federation = BenjiiTwinFederation(event_sink=_event_sink)

# Process-wide shared VectorMesh memory corpus (STORE_ALL / TRAIN_ONLY_KOREID_VALID),
# fused write-through to the sovereign benjii-prime mesh (BENJII_PRIME_MESH_URL),
# fanned out across the configured ecosystem planes (KoreMesh/GlobalMesh/NEXUS/
# graph/gateway/control planes), with the consolidated fan-out mirrored through
# fabric-proxy MCP when FABRIC_PROXY_URL is set. Durable when BENJII_VECTORMESH_PATH
# is set.
_mesh_fanout = MeshFanout(event_sink=_event_sink)
_vectormesh = BenjiiVectorMesh(
    event_sink=_event_sink,
    prime_bridge=PrimeMeshBridge(event_sink=_event_sink),
    mesh_fanout=_mesh_fanout,
)


def get_federation() -> BenjiiTwinFederation:
    """Accessor so tests / callers can share the same federation instance."""
    return _federation


def get_vectormesh() -> BenjiiVectorMesh:
    """Accessor so tests / callers can share the same VectorMesh instance."""
    return _vectormesh


def get_mesh_fanout() -> MeshFanout:
    """Accessor for the process-wide mesh fan-out plane configuration."""
    return _mesh_fanout


class RegisterRequest(BaseModel):
    instanceId: str = Field(..., description="Unique id of the peer Benjii instance")
    endpoint: str = Field(..., description="Reachable endpoint of the instance")
    koreId: Optional[str] = Field(
        default=None, description="Compulsory KoreID (UUID or KID-/KOREID-…)"
    )
    version: str = Field(default="unknown")
    posture: str = Field(default="quantum-sovereign")
    correlationId: Optional[str] = None


class HeartbeatRequest(BaseModel):
    stateSummary: Optional[Dict[str, Any]] = None
    correlationId: Optional[str] = None


class MemoryEntry(BaseModel):
    text: str
    kind: str = "semantic"
    metadata: Optional[Dict[str, Any]] = None
    supersedes: Optional[str] = None


class MemoryIngestRequest(BaseModel):
    entries: List[MemoryEntry]
    correlationId: Optional[str] = None


class BrainFanInRequest(BaseModel):
    records: List[Dict[str, Any]]
    correlationId: Optional[str] = None


@benjii_twin_router.post("/register")
async def register_instance(req: RegisterRequest) -> Dict[str, Any]:
    try:
        record = _federation.register(
            instance_id=req.instanceId,
            endpoint=req.endpoint,
            kore_id=req.koreId,
            version=req.version,
            posture=req.posture,
            correlation_id=req.correlationId,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    # Fail-closed: a quarantined (invalid-KoreID) instance is a 422, not aligned.
    if not record["koreIdValid"]:
        raise HTTPException(
            status_code=422,
            detail={
                "quarantined": True,
                "reason": "missing-or-invalid-koreid",
                "instanceId": record["instanceId"],
            },
        )
    return record


@benjii_twin_router.post("/{instance_id}/heartbeat")
async def instance_heartbeat(instance_id: str, req: HeartbeatRequest) -> Dict[str, Any]:
    try:
        return _federation.heartbeat(
            instance_id,
            state_summary=req.stateSummary,
            correlation_id=req.correlationId,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@benjii_twin_router.get("")
async def list_instances() -> Dict[str, Any]:
    instances = _federation.list()
    return {"count": len(instances), "instances": instances}


@benjii_twin_router.get("/alignment")
async def alignment_snapshot() -> Dict[str, Any]:
    return _federation.alignment_snapshot()


@benjii_twin_router.get("/federation")
async def federation_discovery() -> Dict[str, Any]:
    """Canonical global discovery record for Benjii federation clients.

    This is the KoreNet-side receiver URL. It is deliberately not represented
    as proof of the original external General Benjii: external federation still
    requires the operator-supplied enrollment evidence in
    config/federation/general-benjii-external-enrollment.v1.yaml.
    """
    configured = (os.getenv("BENJII_GLOBAL_FEDERATION_URL") or "").strip()
    base = (
        configured or "https://fastapi.korenet.cloud/api/v1/benjii/twin"
    ).rstrip("/")
    return {
        "service": "benjii-twin-federation",
        "authority": "benjii-prime",
        "authorityMode": "SINGLE_AUTHORITY",
        "globalUrl": base,
        "endpoints": {
            "register": f"{base}/register",
            "alignment": f"{base}/alignment",
            "discovery": f"{base}/federation",
        },
        "authentication": {
            "required": True,
            "permission": "nexus:admin",
            "schemes": ["lick-hmac", "bearer-jwt", "api-key"],
        },
        "externalGeneralBenjii": {
            "connection": "UNVERIFIED",
            "status": "NOT_VERIFIED",
            "enrollmentRecord": "config/federation/general-benjii-external-enrollment.v1.yaml",
            "note": (
                "This is KoreNet's authenticated federation receiver, not evidence "
                "of the original external General Benjii endpoint or authorization."
            ),
        },
    }


@benjii_twin_router.get("/memory/corpus")
async def memory_corpus() -> Dict[str, Any]:
    """Shared VectorMesh corpus stats (recallable vs quarantined vs audited)."""
    return _vectormesh.stats()


@benjii_twin_router.get("/memory/fanout/planes")
async def fanout_planes() -> Dict[str, Any]:
    """Report which ecosystem planes are wired for memory fan-out."""
    return _mesh_fanout.planes_report()


@benjii_twin_router.get("/memory/fanout/health")
async def fanout_health() -> Dict[str, Any]:
    """Read-only health probe of every configured fan-out plane."""
    return _mesh_fanout.monitor()


@benjii_twin_router.post("/memory/decay")
async def memory_decay(
    maxIdleSeconds: int = 86_400, minReinforcement: int = 2
) -> Dict[str, Any]:
    """Dream-cycle decay: evict stale, weakly-reinforced memories from recall."""
    return _vectormesh.decay_stale(
        max_idle_seconds=maxIdleSeconds, min_reinforcement=minReinforcement
    )


@benjii_twin_router.post("/memory/dream-cycle")
async def memory_dream_cycle(
    dryRun: bool = True, maxIdleSeconds: int = 86_400, minReinforcement: int = 2
) -> Dict[str, Any]:
    """Run the dream-mcp maintenance cycle (decay + distill) over the corpus."""
    return run_dream_cycle(
        _vectormesh,
        max_idle_seconds=maxIdleSeconds,
        min_reinforcement=minReinforcement,
        dry_run=dryRun,
    )


@benjii_twin_router.get("/memory/{memory_id}/lineage")
async def memory_lineage(memory_id: str) -> Dict[str, Any]:
    """Return the supersession chain for a memory."""
    try:
        return _vectormesh.lineage(memory_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@benjii_twin_router.post("/memory/{memory_id}/reinforce")
async def memory_reinforce(memory_id: str) -> Dict[str, Any]:
    """Explicitly strengthen a memory (dream-cycle reinforcement)."""
    try:
        return _vectormesh.reinforce(memory_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@benjii_twin_router.post("/{instance_id}/memory")
def ingest_memory(instance_id: str, req: MemoryIngestRequest) -> Dict[str, Any]:
    """Sync memory from a twin into the shared VectorMesh.

    Only an ALIGNED instance with a valid KoreID trains the shared corpus
    (TRAIN_ONLY_KOREID_VALID); otherwise entries are STORE_ALL-audited but
    quarantined and a compliance violation is raised (fail-closed).
    """
    rec = _federation.get(instance_id)
    if rec is None:
        raise HTTPException(
            status_code=404, detail=f"instance '{instance_id}' not registered"
        )
    aligned = rec["state"] == "ALIGNED"
    result = _vectormesh.ingest(
        instance_id=instance_id,
        kore_id=rec.get("koreId"),
        aligned=aligned,
        entries=[e.model_dump() for e in req.entries],
        correlation_id=req.correlationId,
    )
    if not result["admissible"]:
        raise HTTPException(
            status_code=422,
            detail={
                "quarantined": True,
                "reason": "not-aligned-or-missing-koreid",
                "instanceId": instance_id,
            },
        )
    return result


@benjii_twin_router.post("/{instance_id}/memory/brain-fanin")
def brain_fanin(instance_id: str, req: BrainFanInRequest) -> Dict[str, Any]:
    """Fan brain-layer (memory-mcp) records into the shared VectorMesh.

    Same KoreID-gated contract as /memory: only an ALIGNED instance trains the
    shared corpus; otherwise records are STORE_ALL-audited but quarantined.
    """
    rec = _federation.get(instance_id)
    if rec is None:
        raise HTTPException(
            status_code=404, detail=f"instance '{instance_id}' not registered"
        )
    result = fan_in_memory_records(
        _vectormesh,
        instance_id=instance_id,
        kore_id=rec.get("koreId"),
        aligned=rec["state"] == "ALIGNED",
        records=req.records,
        correlation_id=req.correlationId,
    )
    if not result["admissible"]:
        raise HTTPException(
            status_code=422,
            detail={
                "quarantined": True,
                "reason": "not-aligned-or-missing-koreid",
                "instanceId": instance_id,
            },
        )
    return result


@benjii_twin_router.get("/{instance_id}/memory")
async def recall_memory(instance_id: str, q: str, limit: int = 5) -> Dict[str, Any]:
    """Recall from the shared VectorMesh. Only ALIGNED instances may query."""
    rec = _federation.get(instance_id)
    if rec is None:
        raise HTTPException(
            status_code=404, detail=f"instance '{instance_id}' not registered"
        )
    if rec["state"] != "ALIGNED":
        raise HTTPException(
            status_code=403,
            detail=f"instance '{instance_id}' is {rec['state']}, not ALIGNED",
        )
    return _vectormesh.recall(q, limit=limit)


@benjii_twin_router.get("/{instance_id}")
async def get_instance(instance_id: str) -> Dict[str, Any]:
    rec = _federation.get(instance_id)
    if rec is None:
        raise HTTPException(
            status_code=404, detail=f"instance '{instance_id}' not registered"
        )
    return rec


@benjii_twin_router.delete("/{instance_id}")
async def deregister_instance(instance_id: str) -> Dict[str, Any]:
    try:
        return _federation.deregister(instance_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
