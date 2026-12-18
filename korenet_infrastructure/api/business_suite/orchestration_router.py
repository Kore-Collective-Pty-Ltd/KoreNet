"""Business Suite cross-integration orchestration API.

Exposes ``/api/v1/suite/orchestration`` — the BPM ⇄ everything wiring registry,
the immutable cross-integration ledger, a monitoring/health rollup, and a manual
dispatch/replay endpoint. This is the operational surface over
:mod:`~korenet_infrastructure.api.business_suite.orchestrator`.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from .orchestrator import get_orchestrator
from ..business_module_base import utc_now

router = APIRouter(prefix="/api/v1/suite/orchestration", tags=["Business Suite - Orchestration"])


class DispatchRequest(BaseModel):
    source_module: str = Field(default="bpm", min_length=2, max_length=40)
    event_type: str = Field(..., min_length=2, max_length=80)
    entity_id: str = Field(..., min_length=1, max_length=120)
    context: Dict[str, Any] = Field(default_factory=dict)


@router.get("")
def orchestration_index() -> Dict[str, Any]:
    wiring = get_orchestrator().wiring()
    return {"orchestrator": "suite-cross-integration", **wiring, "timestamp": utc_now()}


@router.get("/health")
def orchestration_health(probe: bool = Query(default=False)) -> Dict[str, Any]:
    return get_orchestrator().health(probe=probe)


@router.get("/ledger")
def orchestration_ledger(
    limit: int = Query(default=100, ge=1, le=5000),
    source: Optional[str] = Query(default=None),
    event_type: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    items = get_orchestrator().ledger(limit=limit, source=source, event_type=event_type)
    return {"total": len(items), "dispatches": items, "timestamp": utc_now()}


@router.post("/dispatch")
def orchestration_dispatch(req: DispatchRequest) -> Dict[str, Any]:
    return get_orchestrator().dispatch(req.source_module, req.event_type, req.entity_id, req.context)
