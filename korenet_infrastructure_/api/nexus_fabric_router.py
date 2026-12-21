"""
NEXUS Fabric REST API router — the NEXUS Quantum Global Audit receiver.

Receives consolidated fan-out audit envelopes and exposes the hash-chained
global audit:

  POST /api/v1/nexus/audit            anchor a consolidated fan-out audit
  GET  /api/v1/nexus/audit            list recent audits
  GET  /api/v1/nexus/audit/{id}       get one audit record
  GET  /api/v1/nexus/verify           verify the audit hash-chain integrity
  GET  /api/v1/nexus/stats            chain height / aggregate plane syncs
  GET  /api/v1/nexus/health           liveness
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..services.nexus_fabric import NexusFabric
from ..services.servicebus_event_sink import get_servicebus_event_sink

nexus_fabric_router = APIRouter(prefix="/api/v1/nexus", tags=["NEXUS Fabric"])

_nexus = NexusFabric(event_sink=get_servicebus_event_sink())


def get_nexus() -> NexusFabric:
    return _nexus


class AuditRequest(BaseModel):
    nexusAudit: Optional[Dict[str, Any]] = None
    correlationId: Optional[str] = None
    model_config = {"extra": "allow"}


@nexus_fabric_router.post("/audit")
def anchor_audit(req: AuditRequest) -> Dict[str, Any]:
    audit = req.model_dump()
    correlation_id = audit.pop("correlationId", None)
    return _nexus.anchor(audit, correlation_id=correlation_id)


@nexus_fabric_router.get("/audit")
async def list_audits(limit: int = 50) -> Dict[str, Any]:
    audits = _nexus.list(limit=limit)
    return {"count": len(audits), "audits": audits}


@nexus_fabric_router.get("/verify")
async def verify_chain() -> Dict[str, Any]:
    return _nexus.verify_chain()


@nexus_fabric_router.get("/stats")
async def nexus_stats() -> Dict[str, Any]:
    return _nexus.stats()


@nexus_fabric_router.get("/health")
async def nexus_health() -> Dict[str, Any]:
    s = _nexus.stats()
    return {"status": "healthy", "service": "nexus-fabric", "height": s["height"]}


@nexus_fabric_router.get("/audit/{audit_id}")
async def get_audit(audit_id: str) -> Dict[str, Any]:
    rec = _nexus.get(audit_id)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"audit '{audit_id}' not found")
    return rec
