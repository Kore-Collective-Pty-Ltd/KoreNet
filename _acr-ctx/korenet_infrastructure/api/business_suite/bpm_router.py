"""BPM module - a real, event-sourced Business Process Management engine.

A workflow *definition* is a directed state machine: an ordered list of states
plus allowed transitions. A workflow *instance* advances through those states;
each transition is validated against the definition, persisted as an immutable
sealed event, and fanned out to the Service Bus. Human steps spawn *tasks* and
*approvals*. Nothing here is simulated - state is rebuilt by replaying events.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .core import EntityStore, module_health, status_breakdown
from ..business_module_base import utc_now

router = APIRouter(prefix="/api/v1/bpm", tags=["Business Suite - BPM"])

logger = logging.getLogger("KoreNet.BusinessSuite.BPM")


def _try_dispatch(event_type: str, entity_id: str, context: Dict[str, Any]) -> Dict[str, Any]:
    """Fire a cross-integration dispatch. Best-effort; never breaks the BPM write."""
    try:
        from .orchestrator import get_orchestrator

        return get_orchestrator().dispatch("bpm", event_type, entity_id, context)
    except Exception as exc:  # noqa: BLE001 - cross-integration is best-effort
        logger.warning("bpm xint dispatch failed event=%s id=%s: %s", event_type, entity_id, exc)
        return {"status": "error", "error": str(exc)[:160]}

_DEFS = EntityStore(
    "bpm_definition", id_prefix="WFD", entity_key="definition_id",
    created_action="WORKFLOW_DEFINITION_CREATED", updated_action="WORKFLOW_DEFINITION_UPDATED",
)
_TASKS = EntityStore(
    "bpm_task", id_prefix="TSK", entity_key="task_id",
    created_action="TASK_CREATED", updated_action="TASK_UPDATED",
)
_APPROVALS = EntityStore(
    "bpm_approval", id_prefix="APR", entity_key="approval_id",
    created_action="APPROVAL_CREATED", updated_action="APPROVAL_DECISION",
)


def _instance_reducers() -> Dict[str, Any]:
    def created(state, eid, payload, _evt):
        state[eid] = payload

    def transitioned(state, eid, payload, _evt):
        if eid in state:
            state[eid]["current_state"] = payload.get("to_state", state[eid].get("current_state"))
            state[eid].setdefault("history", []).append({
                "from": payload.get("from_state"), "to": payload.get("to_state"),
                "actor": payload.get("actor"), "at": payload.get("at"),
            })
            state[eid]["updated_at"] = payload.get("at", utc_now())

    def completed(state, eid, payload, _evt):
        if eid in state:
            state[eid]["status"] = "completed"
            state[eid]["current_state"] = payload.get("final_state", state[eid].get("current_state"))
            state[eid]["updated_at"] = payload.get("at", utc_now())

    return {
        "WORKFLOW_INSTANCE_CREATED": created,
        "WORKFLOW_INSTANCE_TRANSITIONED": transitioned,
        "WORKFLOW_INSTANCE_COMPLETED": completed,
    }


_INSTANCES = EntityStore(
    "bpm_instance", id_prefix="WFI", entity_key="instance_id",
    created_action="WORKFLOW_INSTANCE_CREATED", updated_action="WORKFLOW_INSTANCE_UPDATED",
    extra_reducers=_instance_reducers(),
)


# ?? Models ????????????????????????????????????????????????????????????????????
class Transition(BaseModel):
    from_state: str
    to_state: str
    requires_approval: bool = False


class DefinitionCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    states: List[str] = Field(..., min_length=2)
    initial_state: str
    terminal_states: List[str] = Field(default_factory=list)
    transitions: List[Transition] = Field(default_factory=list)


class InstanceCreate(BaseModel):
    definition_id: str
    subject: str = Field(..., min_length=2, max_length=200)
    context: Dict[str, Any] = Field(default_factory=dict)


class TransitionRequest(BaseModel):
    to_state: str
    actor: str = Field(..., min_length=2)
    note: str = Field(default="", max_length=500)


class TaskCreate(BaseModel):
    instance_id: Optional[str] = None
    title: str = Field(..., min_length=2, max_length=200)
    assignee: str = Field(default="", max_length=120)
    due_date: Optional[str] = None


class ApprovalCreate(BaseModel):
    instance_id: Optional[str] = None
    subject: str = Field(..., min_length=2, max_length=200)
    approver: str = Field(..., min_length=2)


class ApprovalDecision(BaseModel):
    decision: str = Field(..., description="approved|rejected")
    note: str = Field(default="", max_length=500)


# ?? Definitions ?????????????????????????????????????????????????????????????????
@router.get("/health")
def bpm_health() -> Dict[str, Any]:
    return module_health("bpm_instance", "bpm", _INSTANCES.count())


@router.post("/definitions")
def create_definition(req: DefinitionCreate) -> Dict[str, Any]:
    if req.initial_state not in req.states:
        raise HTTPException(status_code=422, detail="initial_state must be one of states")
    for t in req.transitions:
        if t.from_state not in req.states or t.to_state not in req.states:
            raise HTTPException(status_code=422, detail=f"transition references unknown state: {t.from_state}->{t.to_state}")
    data = req.model_dump()
    data["transitions"] = [t.model_dump() for t in req.transitions]
    return _DEFS.create(data)


@router.get("/definitions")
def list_definitions() -> Dict[str, Any]:
    items = _DEFS.list()
    return {"total": len(items), "definitions": items}


@router.get("/definitions/{definition_id}")
def get_definition(definition_id: str) -> Dict[str, Any]:
    return _DEFS.get(definition_id)


# ?? Instances + transitions (the engine) ??????????????????????????????????????????
@router.post("/instances")
def start_instance(req: InstanceCreate) -> Dict[str, Any]:
    definition = _DEFS.get(req.definition_id)
    data = req.model_dump()
    data.update({
        "current_state": definition["initial_state"],
        "status": "running",
        "history": [],
    })
    instance = _INSTANCES.create(data, alert=True)
    instance["_xint"] = _try_dispatch("workflow.started", instance["instance_id"], {
        "subject": req.subject, "definition_id": req.definition_id,
        "definition_name": definition.get("name"), **(req.context or {}),
    })
    return instance


@router.get("/instances")
def list_instances(status: Optional[str] = Query(default=None),
                   definition_id: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _INSTANCES.list(filters={"status": status, "definition_id": definition_id})
    return {"total": len(items), "instances": items}


@router.get("/instances/{instance_id}")
def get_instance(instance_id: str) -> Dict[str, Any]:
    return _INSTANCES.get(instance_id)


@router.post("/instances/{instance_id}/transition")
def transition_instance(instance_id: str, req: TransitionRequest) -> Dict[str, Any]:
    instance = _INSTANCES.get(instance_id)
    if instance.get("status") == "completed":
        raise HTTPException(status_code=409, detail="instance already completed")
    definition = _DEFS.get(instance["definition_id"])
    current = instance["current_state"]
    allowed = {(t["from_state"], t["to_state"]): t for t in definition.get("transitions", [])}
    transition = allowed.get((current, req.to_state))
    if transition is None:
        raise HTTPException(
            status_code=409,
            detail=f"illegal transition {current} -> {req.to_state} for definition {definition['definition_id']}",
        )
    now = utc_now()
    _INSTANCES.emit("WORKFLOW_INSTANCE_TRANSITIONED", instance_id, {
        "from_state": current, "to_state": req.to_state,
        "actor": req.actor, "note": req.note, "at": now,
    }, alert=True)

    if transition.get("requires_approval"):
        _APPROVALS.create({
            "instance_id": instance_id, "subject": f"{definition['name']}: {current}->{req.to_state}",
            "approver": req.actor, "status": "pending",
        })

    if req.to_state in definition.get("terminal_states", []):
        _INSTANCES.emit("WORKFLOW_INSTANCE_COMPLETED", instance_id, {
            "final_state": req.to_state, "at": now,
        }, alert=True)
        _try_dispatch("workflow.completed", instance_id, {
            "subject": instance.get("subject"), "definition_id": instance["definition_id"],
            "definition_name": definition.get("name"), "final_state": req.to_state,
            "actor": req.actor, **(instance.get("context") or {}),
        })
    else:
        _try_dispatch("workflow.transitioned", instance_id, {
            "subject": instance.get("subject"), "from_state": current,
            "to_state": req.to_state, "actor": req.actor,
        })

    return _INSTANCES.get(instance_id)


# ?? Tasks ???????????????????????????????????????????????????????????????????????
@router.post("/tasks")
def create_task(req: TaskCreate) -> Dict[str, Any]:
    data = req.model_dump()
    data["status"] = "open"
    return _TASKS.create(data)


@router.get("/tasks")
def list_tasks(status: Optional[str] = Query(default=None),
               assignee: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _TASKS.list(filters={"status": status, "assignee": assignee})
    return {"total": len(items), "tasks": items}


@router.post("/tasks/{task_id}/claim")
def claim_task(task_id: str, assignee: str = Query(...)) -> Dict[str, Any]:
    return _TASKS.update(task_id, {"status": "claimed", "assignee": assignee})


@router.post("/tasks/{task_id}/complete")
def complete_task(task_id: str) -> Dict[str, Any]:
    return _TASKS.update(task_id, {"status": "completed", "completed_at": utc_now()})


# ?? Approvals ??????????????????????????????????????????????????????????????????????
@router.post("/approvals")
def create_approval(req: ApprovalCreate) -> Dict[str, Any]:
    data = req.model_dump()
    data["status"] = "pending"
    approval = _APPROVALS.create(data, alert=True)
    approval["_xint"] = _try_dispatch("approval.requested", approval["approval_id"], {
        "subject": req.subject, "approver": req.approver,
        "instance_id": req.instance_id, "actor": req.approver,
    })
    return approval


@router.get("/approvals")
def list_approvals(status: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _APPROVALS.list(filters={"status": status})
    return {"total": len(items), "approvals": items}


@router.post("/approvals/{approval_id}/decision")
def decide_approval(approval_id: str, req: ApprovalDecision) -> Dict[str, Any]:
    if req.decision not in ("approved", "rejected"):
        raise HTTPException(status_code=422, detail="decision must be approved|rejected")
    updated = _APPROVALS.update(approval_id, {
        "status": req.decision, "decision_note": req.note, "decided_at": utc_now(),
    }, alert=True)
    updated["_xint"] = _try_dispatch("approval.decided", approval_id, {
        "decision": req.decision, "approval_id": approval_id, "note": req.note,
    })
    return updated


# ?? Dashboard ??????????????????????????????????????????????????????????????????????
@router.get("/dashboard")
def bpm_dashboard() -> Dict[str, Any]:
    instances = _INSTANCES.list()
    tasks = _TASKS.list()
    approvals = _APPROVALS.list()
    return {
        "definitions": _DEFS.count(),
        "instances_total": len(instances),
        "instances_by_status": status_breakdown(instances),
        "instances_by_state": status_breakdown(instances, "current_state"),
        "tasks_by_status": status_breakdown(tasks),
        "open_tasks": len([t for t in tasks if t.get("status") == "open"]),
        "approvals_by_status": status_breakdown(approvals),
        "pending_approvals": len([a for a in approvals if a.get("status") == "pending"]),
        "timestamp": utc_now(),
    }
