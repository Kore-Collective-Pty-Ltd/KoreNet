"""Portal ecosystem API - NCD, CRM, Admin, SuperAdmin, Academy, Suite federation."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Query
from pydantic import BaseModel, Field

from korenet_infrastructure.services.portal_ecosystem_orchestrator import (
    cross_integrate,
    deploy,
    ecosystem_health,
    enhance,
    monitor,
    orchestrate,
    triple_cycle,
    validate,
)

portal_ecosystem_router = APIRouter(
    prefix="/api/v1/portals/ecosystem",
    tags=["Portal Ecosystem"],
)


class PortalValidateRequest(BaseModel):
    failClosed: bool = Field(default=True, alias="fail_closed")
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")


class PortalCrossIntegrateRequest(BaseModel):
    targets: Optional[List[str]] = None
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")


class PortalOrchestrateRequest(BaseModel):
    phases: Optional[List[str]] = None
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")


class PortalTripleCycleRequest(BaseModel):
    repeat: int = Field(default=3, ge=1, le=10)
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")


@portal_ecosystem_router.get("/health")
async def portal_ecosystem_health(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return ecosystem_health(correlation_id=correlation_id)


@portal_ecosystem_router.post("/enhance")
async def portal_ecosystem_enhance(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return enhance(correlation_id=correlation_id)


@portal_ecosystem_router.post("/validate")
async def portal_ecosystem_validate(
    body: PortalValidateRequest = Body(default_factory=PortalValidateRequest),
) -> Dict[str, Any]:
    return validate(correlation_id=body.correlationId, fail_closed=body.failClosed)


@portal_ecosystem_router.post("/cross-integrate")
async def portal_ecosystem_cross_integrate(
    body: PortalCrossIntegrateRequest = Body(default_factory=PortalCrossIntegrateRequest),
) -> Dict[str, Any]:
    return cross_integrate(correlation_id=body.correlationId, targets=body.targets)


@portal_ecosystem_router.post("/orchestrate")
async def portal_ecosystem_orchestrate(
    body: PortalOrchestrateRequest = Body(default_factory=PortalOrchestrateRequest),
) -> Dict[str, Any]:
    return orchestrate(correlation_id=body.correlationId, phases=body.phases)


@portal_ecosystem_router.get("/monitor")
async def portal_ecosystem_monitor(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return monitor(correlation_id=correlation_id)


@portal_ecosystem_router.get("/deploy-manifest")
async def portal_ecosystem_deploy(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return deploy(correlation_id=correlation_id)


@portal_ecosystem_router.post("/triple-cycle")
async def portal_ecosystem_triple_cycle(
    body: PortalTripleCycleRequest = Body(default_factory=PortalTripleCycleRequest),
) -> Dict[str, Any]:
    """Validate, monitor, deploy repeated N times (default 3)."""
    return triple_cycle(correlation_id=body.correlationId, repeat=body.repeat)
