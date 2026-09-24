"""
Sovereign Gateway REST API router — validated mirror receiver.

Receives memory envelopes mirrored by the fan-out engine and exposes:

  POST /api/v1/gateway/mirror         validate + record a mirrored envelope
  GET  /api/v1/gateway/mirrors        list recent mirrors
  GET  /api/v1/gateway/mirrors/{id}   get one mirror
  GET  /api/v1/gateway/stats          accepted / rejected counts
  GET  /api/v1/gateway/health         liveness

Fail-closed: an invalid envelope is refused with 422 and never stored.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..services.sovereign_gateway import SovereignGateway

sovereign_gateway_router = APIRouter(
    prefix="/api/v1/gateway", tags=["Sovereign Gateway"]
)

_gateway = SovereignGateway()


def get_gateway() -> SovereignGateway:
    return _gateway


class MirrorRequest(BaseModel):
    envelope: Optional[Dict[str, Any]] = None
    correlationId: Optional[str] = None
    model_config = {"extra": "allow"}


@sovereign_gateway_router.post("/mirror")
async def mirror(req: MirrorRequest) -> Dict[str, Any]:
    body = req.model_dump()
    correlation_id = body.get("correlationId")
    # Accept either {"envelope": {...}} (fan-out shape) or a bare envelope.
    envelope = body.get("envelope")
    if not isinstance(envelope, dict):
        envelope = {
            k: v
            for k, v in body.items()
            if k not in ("envelope", "correlationId", "validation")
        }
    result = _gateway.mirror(envelope, correlation_id=correlation_id)
    if not result["accepted"]:
        raise HTTPException(
            status_code=422,
            detail={"rejected": True, "reason": result["reason"]},
        )
    return result


@sovereign_gateway_router.get("/mirrors")
async def list_mirrors(limit: int = 50) -> Dict[str, Any]:
    mirrors = _gateway.list(limit=limit)
    return {"count": len(mirrors), "mirrors": mirrors}


@sovereign_gateway_router.get("/stats")
async def gateway_stats() -> Dict[str, Any]:
    return _gateway.stats()


@sovereign_gateway_router.get("/health")
async def gateway_health() -> Dict[str, Any]:
    s = _gateway.stats()
    return {
        "status": "healthy",
        "service": "sovereign-gateway",
        "accepted": s["accepted"],
        "rejected": s["rejected"],
    }


@sovereign_gateway_router.get("/mirrors/{mirror_id}")
async def get_mirror(mirror_id: str) -> Dict[str, Any]:
    rec = _gateway.get(mirror_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"mirror '{mirror_id}' not found")
    return rec
