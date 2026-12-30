"""
NEXUS Hub REST API — central integration catalog and control surface.

Read endpoints expose the fleet integration catalog, dependency graph, mesh
plane posture, and NEXUS audit state. Write endpoints are audit-only control
operations: they register integration metadata or anchor operational events in
the NEXUS chain. They never execute payment, settlement, ledger, vault, or
bank instructions.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from ..services.nexus_hub import NexusHub
from ..services.servicebus_event_sink import get_servicebus_event_sink
from .benjii_twin_router import get_mesh_fanout
from .nexus_fabric_router import get_nexus

nexus_hub_router = APIRouter(prefix="/api/v1/nexus/hub", tags=["NEXUS Hub"])

_hub = NexusHub(
    nexus=get_nexus(),
    mesh_fanout=get_mesh_fanout(),
    event_sink=get_servicebus_event_sink(),
)


def get_hub() -> NexusHub:
    return _hub


class IntegrationRegistrationRequest(BaseModel):
    integrationId: str = Field(..., min_length=2, max_length=97)
    name: Optional[str] = None
    kind: str = "service"
    domain: Optional[str] = None
    endpoint: Optional[str] = None
    healthPath: Optional[str] = None
    capabilities: Optional[List[str]] = None
    dependencies: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None
    correlationId: Optional[str] = None
    model_config = {"extra": "allow"}


class IntegrationEventRequest(BaseModel):
    eventType: str = Field(..., min_length=1, max_length=160)
    data: Optional[Dict[str, Any]] = None
    correlationId: Optional[str] = None
    model_config = {"extra": "forbid"}


@nexus_hub_router.get("/health")
async def hub_health() -> Dict[str, Any]:
    overview = _hub.overview()
    verify = overview["audit"]["verify"]
    degraded = (
        not verify.get("valid")
        or bool(overview["catalog"].get("inventoryError"))
        or bool(overview["architecture"]["reservedIdentityConflicts"])
    )
    return {
        "status": "degraded" if degraded else "healthy",
        "service": "nexus-hub",
        "canonicalProduct": "KoreNexus",
        "reservedIdentityConflicts": overview["architecture"][
            "reservedIdentityConflicts"
        ],
        "auditValid": bool(verify.get("valid")),
        "auditHeight": verify.get("height", 0),
        "catalogCount": overview["catalog"]["count"],
        "inventoryError": overview["catalog"].get("inventoryError"),
        "provenance": overview["provenance"],
    }


@nexus_hub_router.get("/architecture")
async def hub_architecture() -> Dict[str, Any]:
    """Canonical KoreNexus architecture; inherits the existing nexus:admin gate."""
    return _hub.architecture()


@nexus_hub_router.get("/overview")
async def hub_overview() -> Dict[str, Any]:
    return _hub.overview()


@nexus_hub_router.get("/integrations")
async def list_integrations(
    kind: Optional[str] = None,
    domain: Optional[str] = None,
    source: Optional[str] = None,
    limit: int = Query(default=500, ge=1, le=2000),
) -> Dict[str, Any]:
    items = _hub.catalog()
    if kind:
        items = [i for i in items if i.get("kind") == kind]
    if domain:
        items = [i for i in items if i.get("domain") == domain]
    if source:
        items = [i for i in items if i.get("source") == source]
    items = items[:limit]
    return {"count": len(items), "integrations": items}


@nexus_hub_router.post("/integrations")
def register_integration(req: IntegrationRegistrationRequest) -> Dict[str, Any]:
    payload = req.model_dump()
    correlation_id = payload.pop("correlationId", None)
    try:
        return _hub.register_integration(payload, correlation_id=correlation_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@nexus_hub_router.get("/integrations/{integration_id}")
async def get_integration(integration_id: str) -> Dict[str, Any]:
    item = _hub.get(integration_id)
    if item is None:
        raise HTTPException(
            status_code=404, detail=f"integration '{integration_id}' not found"
        )
    return item


@nexus_hub_router.post("/integrations/{integration_id}/probe")
def probe_integration(
    integration_id: str,
    timeout: float = Query(default=5.0, ge=0.5, le=30.0),
) -> Dict[str, Any]:
    try:
        return _hub.probe(integration_id, timeout=timeout)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@nexus_hub_router.post("/integrations/{integration_id}/events")
def record_integration_event(
    integration_id: str, req: IntegrationEventRequest
) -> Dict[str, Any]:
    try:
        return _hub.record_integration_event(
            integration_id,
            req.eventType,
            req.data,
            correlation_id=req.correlationId,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@nexus_hub_router.get("/graph")
async def integration_graph() -> Dict[str, Any]:
    return _hub.graph()


@nexus_hub_router.get("/planes")
async def fanout_plane_report() -> Dict[str, Any]:
    return get_mesh_fanout().planes_report()


@nexus_hub_router.get("/planes/health")
async def fanout_plane_health() -> Dict[str, Any]:
    # Explicit live probe. Unconfigured planes remain honestly reported as
    # not-configured by MeshFanout.monitor().
    return get_mesh_fanout().monitor()


@nexus_hub_router.post("/afri-commodity-nexus/register")
def register_afri_commodity_nexus() -> Dict[str, Any]:
    """Anchor the catalogued Afri Commodity Nexus contract in the NEXUS chain."""
    item = _hub.get("afri-commodity-nexus")
    if item is None:
        raise HTTPException(
            status_code=404, detail="afri-commodity-nexus not catalogued"
        )
    try:
        return _hub.register_integration(item)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@nexus_hub_router.get("/afri-commodity-nexus/status")
async def afri_commodity_nexus_status(live: bool = False) -> Dict[str, Any]:
    try:
        return _hub.afri_commodity_status(live=live)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@nexus_hub_router.post("/afri-commodity-nexus/events")
def record_afri_commodity_event(req: IntegrationEventRequest) -> Dict[str, Any]:
    try:
        return _hub.record_integration_event(
            "afri-commodity-nexus",
            req.eventType,
            req.data,
            correlation_id=req.correlationId,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
