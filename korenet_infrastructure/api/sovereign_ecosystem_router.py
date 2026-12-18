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
from korenet_infrastructure.services.regulatory_ecosystem_service import (
    certifications_snapshot,
    depository_snapshot,
    probe_control_planes,
    regulatory_dashboard,
    registrations_snapshot,
    regulatory_reporting_snapshot,
    topology_hydration_snapshot,
    validate_regulatory,
    validations_snapshot,
)
from korenet_infrastructure.services.life_ecosystem_service import (
    life_cutover_gate_status,
    life_ladder_dashboard,
    life_ladder_snapshot,
    life_rung_snapshot,
    validate_life_ladder,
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


class EcosystemLifeValidateRequest(BaseModel):
    failClosed: bool = Field(default=True, alias="fail_closed")
    allowAmber: bool = Field(default=False, alias="allow_amber")
    correlationId: Optional[str] = Field(default=None, alias="correlation_id")


class EcosystemApplyParallelRequest(BaseModel):
    parallel: int = Field(default=40, ge=1, le=128)
    repeat: int = Field(default=5, ge=1, le=20)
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


@sovereign_ecosystem_router.get("/regulatory/dashboard")
async def sovereign_regulatory_dashboard(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import (
        apply_omega777_envelope,
    )

    return apply_omega777_envelope(
        regulatory_dashboard(correlation_id=correlation_id),
        operation="REGULATORY_DASHBOARD",
    )


@sovereign_ecosystem_router.post("/regulatory/validate")
async def sovereign_regulatory_validate(
    body: EcosystemValidateRequest = Body(default_factory=EcosystemValidateRequest),
) -> Dict[str, Any]:
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import (
        apply_omega777_envelope,
    )

    return apply_omega777_envelope(
        validate_regulatory(correlation_id=body.correlationId, fail_closed=body.failClosed),
        operation="REGULATORY_VALIDATE",
    )


@sovereign_ecosystem_router.get("/registrations")
async def sovereign_registrations() -> Dict[str, Any]:
    return registrations_snapshot()


@sovereign_ecosystem_router.get("/depository")
async def sovereign_depository() -> Dict[str, Any]:
    return depository_snapshot()


@sovereign_ecosystem_router.get("/certifications")
async def sovereign_certifications() -> Dict[str, Any]:
    return certifications_snapshot()


@sovereign_ecosystem_router.get("/regulatory/reporting")
async def sovereign_regulatory_reporting() -> Dict[str, Any]:
    return regulatory_reporting_snapshot()


@sovereign_ecosystem_router.get("/validations")
async def sovereign_validations(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    return validations_snapshot(correlation_id=correlation_id)


@sovereign_ecosystem_router.get("/topology/hydration-status")
async def sovereign_topology_hydration() -> Dict[str, Any]:
    return topology_hydration_snapshot()


@sovereign_ecosystem_router.get("/control-planes")
async def sovereign_control_planes() -> Dict[str, Any]:
    planes = probe_control_planes()
    live = sum(1 for p in planes if p.get("healthy"))
    return {"total": len(planes), "live": live, "controlPlanes": planes}


@sovereign_ecosystem_router.post("/apply-parallel")
async def sovereign_apply_parallel(
    body: EcosystemApplyParallelRequest = Body(default_factory=EcosystemApplyParallelRequest),
) -> Dict[str, Any]:
    from korenet_infrastructure.services.ecosystem_parallel_apply import (
        apply_parallel_ecosystem,
    )

    return apply_parallel_ecosystem(
        correlation_id=body.correlationId,
        parallel=body.parallel,
        repeat=body.repeat,
    )


@sovereign_ecosystem_router.get("/life/ladder")
async def sovereign_life_ladder(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
    seal_evidence: bool = Query(default=False, alias="sealEvidence"),
) -> Dict[str, Any]:
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import (
        apply_omega777_envelope,
    )

    return apply_omega777_envelope(
        life_ladder_snapshot(correlation_id=correlation_id, seal_evidence=seal_evidence),
        operation="LIFE_LADDER",
    )


@sovereign_ecosystem_router.get("/life/ladder/dashboard")
async def sovereign_life_ladder_dashboard(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import (
        apply_omega777_envelope,
    )

    return apply_omega777_envelope(
        life_ladder_dashboard(correlation_id=correlation_id),
        operation="LIFE_LADDER_DASHBOARD",
    )


@sovereign_ecosystem_router.get("/life/ladder/rungs/{rung}")
async def sovereign_life_ladder_rung(
    rung: str,
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import (
        apply_omega777_envelope,
    )

    return apply_omega777_envelope(
        life_rung_snapshot(rung, correlation_id=correlation_id),
        operation=f"LIFE_RUNG_{rung.upper()}",
    )


@sovereign_ecosystem_router.post("/life/ladder/validate")
async def sovereign_life_ladder_validate(
    body: EcosystemLifeValidateRequest = Body(default_factory=EcosystemLifeValidateRequest),
) -> Dict[str, Any]:
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import (
        apply_omega777_envelope,
    )

    return apply_omega777_envelope(
        validate_life_ladder(
            correlation_id=body.correlationId,
            fail_closed=body.failClosed,
            allow_amber=body.allowAmber,
        ),
        operation="LIFE_VALIDATE",
    )


@sovereign_ecosystem_router.get("/life/cutover-gate")
async def sovereign_life_cutover_gate(
    correlation_id: Optional[str] = Query(default=None, alias="correlationId"),
) -> Dict[str, Any]:
    from korenet_infrastructure.services.sovereign_ecosystem_orchestrator import (
        apply_omega777_envelope,
    )

    return apply_omega777_envelope(
        life_cutover_gate_status(correlation_id=correlation_id),
        operation="LIFE_CUTOVER_GATE",
    )
