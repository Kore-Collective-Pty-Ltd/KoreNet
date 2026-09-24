"""Institution mesh API — registry, two-way comms, and sovereign BPM orchestration."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from korenet_infrastructure.sovereign.bpm_sovereign_orchestrator import (
    get_bpm_sovereign_orchestrator,
)
from korenet_infrastructure.sovereign.institution_comms_bridge import (
    get_institution_comms_bridge,
)
from korenet_infrastructure.sovereign.institution_registry import (
    get_institution,
    list_by_type,
    load_all_institutions,
    registry_summary,
)

router = APIRouter(prefix="/api/v1/institution-mesh", tags=["Institution Mesh"])


class InboundEvent(BaseModel):
    correlationId: Optional[str] = None
    eventType: str = Field(default="INSTITUTION_MESSAGE")
    payload: Dict[str, Any] = Field(default_factory=dict)


class RouteEvent(BaseModel):
    correlationId: Optional[str] = None
    eventType: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    controlPlaneIds: Optional[List[str]] = None


class StartFlowRequest(BaseModel):
    flowType: str
    institutionId: str
    correlationId: Optional[str] = None
    context: Dict[str, Any] = Field(default_factory=dict)


class TransitionRequest(BaseModel):
    workflowId: str
    toState: str
    actor: str
    note: str = ""
    correlationId: Optional[str] = None


@router.get("/health")
async def mesh_health() -> Dict[str, Any]:
    bridge = get_institution_comms_bridge()
    return {"status": "healthy", "service": "institution-mesh", **bridge.mesh_status()}


@router.get("/registry/summary")
async def mesh_registry_summary() -> Dict[str, Any]:
    return registry_summary()


@router.get("/registry")
async def mesh_registry(
    type: Optional[str] = Query(default=None, alias="type"),
) -> Dict[str, Any]:
    items = list_by_type(type) if type else load_all_institutions()
    return {"count": len(items), "institutions": items}


@router.get("/registry/{institution_id}")
async def mesh_registry_item(institution_id: str) -> Dict[str, Any]:
    inst = get_institution(institution_id)
    if not inst:
        raise HTTPException(status_code=404, detail=f"Institution not found: {institution_id}")
    return inst


@router.post("/comms/inbound/{institution_id}")
async def mesh_comms_inbound(institution_id: str, body: InboundEvent) -> Dict[str, Any]:
    bridge = get_institution_comms_bridge()
    payload = {"eventType": body.eventType, **body.payload}
    return bridge.publish_inbound(institution_id, payload, correlation_id=body.correlationId)


@router.post("/comms/route/{institution_id}")
async def mesh_comms_route(institution_id: str, body: RouteEvent) -> Dict[str, Any]:
    bridge = get_institution_comms_bridge()
    return bridge.route_to_control_planes(
        institution_id,
        body.eventType,
        body.payload,
        control_plane_ids=body.controlPlaneIds,
    )


@router.get("/bpm/flows")
async def mesh_bpm_flows() -> Dict[str, Any]:
    orch = get_bpm_sovereign_orchestrator()
    return {"flows": orch.list_flows()}


@router.post("/bpm/start")
async def mesh_bpm_start(body: StartFlowRequest) -> Dict[str, Any]:
    orch = get_bpm_sovereign_orchestrator()
    try:
        return orch.start_flow(
            body.flowType,
            institution_id=body.institutionId,
            correlation_id=body.correlationId,
            context=body.context,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/bpm/transition")
async def mesh_bpm_transition(body: TransitionRequest) -> Dict[str, Any]:
    orch = get_bpm_sovereign_orchestrator()
    return orch.transition(
        body.workflowId,
        to_state=body.toState,
        actor=body.actor,
        note=body.note,
        correlation_id=body.correlationId,
    )


@router.post("/wire/all")
async def mesh_wire_all() -> Dict[str, Any]:
    """Activate two-way comms handlers for every registry institution."""
    bridge = get_institution_comms_bridge()
    institutions = load_all_institutions()
    wired = 0
    for inst in institutions:
        result = bridge.publish_inbound(
            str(inst["id"]),
            {"eventType": "MESH_WIREUP", "action": "activate_two_way_comms"},
        )
        if result.get("success"):
            wired += 1
    return {
        "success": True,
        "wiredCount": wired,
        "totalCount": len(institutions),
        "mesh": bridge.mesh_status(),
    }


@router.post("/wire/vaults")
async def mesh_wire_vaults() -> Dict[str, Any]:
    """Wire royal, corporate, sovereign, and master vault control planes."""
    from korenet_infrastructure.sovereign.sovereign_vault_stack import get_sovereign_vault_stack

    bridge = get_institution_comms_bridge()
    vault_planes = ["VAULTS", "ROYAL_VAULTS", "CORPORATE_VAULTS", "SOVEREIGN_VAULTS"]
    wired = 0
    results: Dict[str, Any] = {}
    for plane_id in vault_planes:
        result = bridge.publish_inbound(
            plane_id,
            {"eventType": "MESH_WIREUP", "action": "SYNC_VAULTS"},
        )
        results[plane_id] = result
        if result.get("success"):
            wired += 1
    stack_result = get_sovereign_vault_stack().activate_full_stack()
    return {
        "success": stack_result.get("success", True),
        "noStubs": True,
        "wiredCount": wired,
        "vaultPlanes": vault_planes,
        "planeResults": results,
        "stack": stack_result,
        "mesh": bridge.mesh_status(),
    }


@router.get("/eventbus/hub/status")
async def mesh_eventbus_hub_status() -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.eventbus_two_way_integration import (
        get_eventbus_two_way_hub,
    )

    hub = get_eventbus_two_way_hub()
    if not hub.initialized:
        from korenet_infrastructure.sovereign.eventbus_two_way_integration import (
            activate_eventbus_two_way_integration,
        )

        activate_eventbus_two_way_integration(start_receivers=False)
    return {"noStubs": True, **hub.get_dashboard()}


@router.post("/eventbus/hub/activate")
async def mesh_eventbus_hub_activate() -> Dict[str, Any]:
    from korenet_infrastructure.sovereign.eventbus_two_way_integration import (
        activate_eventbus_two_way_integration,
    )

    return activate_eventbus_two_way_integration(start_receivers=True)


@router.get("/registry/by-type/{institution_type}")
async def mesh_registry_by_type(institution_type: str) -> Dict[str, Any]:
    items = list_by_type(institution_type)
    return {"type": institution_type, "count": len(items), "institutions": items}
