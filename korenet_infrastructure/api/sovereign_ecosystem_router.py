"""Sovereign ecosystem API - full-stack enhance/validate/cross-integrate/orchestrate/monitor/deploy."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Query
from pydantic import BaseModel, Field

from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import (
    cross_integrate,
    deploy,
    ecosystem_health,
    enhance,
    monitor,
    orchestrate,
    validate,
)

sovereign_ecosystem_router = APIRouter(
    prefix="/api/v1/sovereign/ecosystem",
    tags=["Sovereign Ecosystem"],
)


class EcosystemOrchestrateRequest(BaseModel):
    phases: Optional[List[str]] = None
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")


class EcosystemCrossIntegrateRequest(BaseModel):
    targets: Optional[List[str]] = None
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")


class EcosystemValidateRequest(BaseModel):
    failClosed: bool = Field(default=True, alias="fail_closed")
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")


@sovereign_ecosystem_router.get("/health")
async def sovereign_ecosystem_health(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return ecosystem_health(correlation_id=correlation_id)


@sovereign_ecosystem_router.post("/enhance")
async def sovereign_ecosystem_enhance(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return enhance(correlation_id=correlation_id)


@sovereign_ecosystem_router.post("/validate")
async def sovereign_ecosystem_validate(
    body: EcosystemValidateRequest = Body(default_factory=EcosystemValidateRequest),
) -> Dict[str, Any]:
    return validate(correlation_id=body.correlationId, fail_closed=body.failClosed)


@sovereign_ecosystem_router.post("/cross-integrate")
async def sovereign_ecosystem_cross_integrate(
    body: EcosystemCrossIntegrateRequest = Body(default_factory=EcosystemCrossIntegrateRequest),
) -> Dict[str, Any]:
    return cross_integrate(correlation_id=body.correlationId, targets=body.targets)


@sovereign_ecosystem_router.post("/orchestrate")
async def sovereign_ecosystem_orchestrate(
    body: EcosystemOrchestrateRequest = Body(default_factory=EcosystemOrchestrateRequest),
) -> Dict[str, Any]:
    return orchestrate(correlation_id=body.correlationId, phases=body.phases)


@sovereign_ecosystem_router.get("/monitor")
async def sovereign_ecosystem_monitor(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return monitor(correlation_id=correlation_id)


@sovereign_ecosystem_router.get("/deploy-manifest")
async def sovereign_ecosystem_deploy(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return deploy(correlation_id=correlation_id)
