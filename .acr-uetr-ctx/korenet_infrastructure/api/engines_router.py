"""
FastAPI router for KoreNet sovereign engines.

Exposes REST endpoints for:
- LICK Engine (signing, validation, all variants)
- UV Engine (asset visibility, state transitions)
- Quantum Handshake Engine (handshake, MPC signing)
- Parallel Engine (batch execution, tier management)
- Redundancy Engine (triple redundancy operations)
- Sovereign Orchestrator (unified pipeline)
"""

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from korenet_infrastructure.engines.lick_engine import LICKEngine
from korenet_infrastructure.engines.parallel_engine import ParallelEngine
from korenet_infrastructure.engines.quantum_handshake_engine import (
    QuantumHandshakeEngine,
)
from korenet_infrastructure.engines.redundancy_engine import RedundancyEngine
from korenet_infrastructure.engines.sovereign_orchestrator import SovereignOrchestrator
from korenet_infrastructure.engines.uv_engine import UVEngine

logger = logging.getLogger("KoreNet.EnginesRouter")

router = APIRouter(prefix="/api/v1/engines", tags=["engines"])

# ---------------------------------------------------------------------------
# Singleton engine instances
# ---------------------------------------------------------------------------
_lick = LICKEngine()
_uv = UVEngine()
_quantum = QuantumHandshakeEngine()
_parallel = ParallelEngine(tier="PARALLEL_40")
_redundancy = RedundancyEngine(mode="EXECUTE_ALL")
_orchestrator = SovereignOrchestrator()


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class LICKSignRequest(BaseModel):
    payload: Dict[str, Any]
    variant: str = "any"
    timestamp: Optional[str] = None


class LICKValidateRequest(BaseModel):
    payload: Dict[str, Any]
    signature: str
    timestamp: str
    variant: str = "any"


class UVRegisterRequest(BaseModel):
    asset_id: str
    bank_slug: str = ""
    kore_id: str = ""
    uetr: str = ""
    amount: float = 0.0
    currency: str = "USD"
    mode: str = "standard"


class UVTransitionRequest(BaseModel):
    asset_id: str
    target_state: str
    mode: Optional[str] = None
    reason: str = ""


class QHHandshakeRequest(BaseModel):
    node_a: str
    node_b: str
    protocol: str = "QKD-BB84"


class MPCSignRequest(BaseModel):
    payload: Dict[str, Any]
    participating_nodes: Optional[List[str]] = None


class ParallelTierRequest(BaseModel):
    tier: str = Field(
        ..., description="PARALLEL_10, PARALLEL_20, PARALLEL_30, PARALLEL_40, PARALLEL_50, or PARALLEL_250"
    )


class RedundancyModeRequest(BaseModel):
    mode: str = Field(..., description="EXECUTE_ALL, MAJORITY, or FAILOVER")


# ---------------------------------------------------------------------------
# LICK Engine endpoints
# ---------------------------------------------------------------------------


@router.get("/lick/variants")
async def lick_list_variants() -> Dict[str, Any]:
    return {"variants": _lick.get_variants()}


@router.post("/lick/sign")
def lick_sign(req: LICKSignRequest) -> Dict[str, Any]:
    try:
        sig = _lick.sign(req.payload, req.variant, req.timestamp)
        return sig.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/lick/sign-all")
def lick_sign_all(req: LICKSignRequest) -> Dict[str, Any]:
    try:
        multi = _lick.sign_all_variants(req.payload, req.timestamp)
        return multi.to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/lick/validate")
def lick_validate(req: LICKValidateRequest) -> Dict[str, Any]:
    result = _lick.validate(req.payload, req.signature, req.timestamp, req.variant)
    if not result.valid:
        raise HTTPException(status_code=401, detail=result.reason)
    return result.to_dict()


@router.get("/lick/dashboard")
async def lick_dashboard() -> Dict[str, Any]:
    return _lick.get_dashboard()


# ---------------------------------------------------------------------------
# UV Engine endpoints
# ---------------------------------------------------------------------------


@router.post("/uv/register")
def uv_register(req: UVRegisterRequest) -> Dict[str, Any]:
    asset = _uv.register_asset(
        asset_id=req.asset_id,
        bank_slug=req.bank_slug,
        kore_id=req.kore_id,
        uetr=req.uetr,
        amount=req.amount,
        currency=req.currency,
        mode=req.mode,
    )
    return asset.to_dict()


@router.post("/uv/transition")
def uv_transition(req: UVTransitionRequest) -> Dict[str, Any]:
    try:
        t = _uv.transition(req.asset_id, req.target_state, req.mode, req.reason)
        return t.to_dict()
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/uv/progress-to-spendable/{asset_id}")
def uv_progress_to_spendable(asset_id: str, mode: str = "standard") -> Dict[str, Any]:
    try:
        transitions = _uv.progress_to_spendable(asset_id, mode)
        return {"transitions": [t.to_dict() for t in transitions]}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/uv/asset/{asset_id}")
async def uv_get_asset(asset_id: str) -> Dict[str, Any]:
    asset = _uv.get_asset(asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail=f"Asset not found: {asset_id}")
    return asset.to_dict()


@router.get("/uv/dashboard")
async def uv_dashboard() -> Dict[str, Any]:
    return _uv.get_dashboard()


# ---------------------------------------------------------------------------
# Quantum Handshake endpoints
# ---------------------------------------------------------------------------


@router.post("/quantum/handshake")
def quantum_handshake(req: QHHandshakeRequest) -> Dict[str, Any]:
    result = _quantum.handshake(req.node_a, req.node_b, req.protocol)
    return result.to_dict()


@router.post("/quantum/handshake-all")
def quantum_handshake_all() -> Dict[str, Any]:
    return _quantum.handshake_all_nodes()


@router.post("/quantum/mpc-sign")
def quantum_mpc_sign(req: MPCSignRequest) -> Dict[str, Any]:
    return _quantum.mpc_sign(req.payload, req.participating_nodes)


@router.get("/quantum/nodes")
async def quantum_nodes() -> Dict[str, Any]:
    return {"nodes": _quantum.get_node_info()}


@router.get("/quantum/dashboard")
async def quantum_dashboard() -> Dict[str, Any]:
    return _quantum.get_dashboard()


# ---------------------------------------------------------------------------
# Parallel Engine endpoints
# ---------------------------------------------------------------------------


@router.post("/parallel/set-tier")
def parallel_set_tier(req: ParallelTierRequest) -> Dict[str, Any]:
    try:
        return _parallel.set_tier(req.tier)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/parallel/dashboard")
async def parallel_dashboard() -> Dict[str, Any]:
    return _parallel.get_dashboard()


# ---------------------------------------------------------------------------
# Redundancy Engine endpoints
# ---------------------------------------------------------------------------


@router.post("/redundancy/set-mode")
def redundancy_set_mode(req: RedundancyModeRequest) -> Dict[str, Any]:
    try:
        return _redundancy.set_mode(req.mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/redundancy/dashboard")
async def redundancy_dashboard() -> Dict[str, Any]:
    return _redundancy.get_dashboard()


# ---------------------------------------------------------------------------
# Sovereign Orchestrator endpoints
# ---------------------------------------------------------------------------


@router.post("/sovereign/bootstrap-quantum")
def sovereign_bootstrap_quantum() -> Dict[str, Any]:
    return _orchestrator.bootstrap_quantum_mesh()


@router.get("/sovereign/dashboard")
async def sovereign_dashboard() -> Dict[str, Any]:
    return _orchestrator.get_dashboard()


# ---------------------------------------------------------------------------
# Unified dashboard
# ---------------------------------------------------------------------------


@router.get("/dashboard")
async def engines_dashboard() -> Dict[str, Any]:
    return {
        "lick": _lick.get_dashboard(),
        "uv": _uv.get_dashboard(),
        "quantum": _quantum.get_dashboard(),
        "parallel": _parallel.get_dashboard(),
        "redundancy": _redundancy.get_dashboard(),
        "sovereign": _orchestrator.get_dashboard(),
    }


# NOTE: uetr_search_router is registered directly on the FastAPI app in
# app.py (not nested here) to avoid double-prefix concatenation.
# engines_router prefix is /api/v1/engines and uetr_search_router prefix
# is /api/v1/uetr — nesting would produce /api/v1/engines/api/v1/uetr/…
# which is not the intended path.
