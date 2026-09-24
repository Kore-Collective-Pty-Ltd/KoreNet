"""Workspace module - collaborative workspaces, members, channels, docs, tasks.

Event-sourced workspaces with membership, channels, shared documents and tasks.
Cross-links to HR (members reference employee emails) without hard coupling.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .core import EntityStore, module_health, status_breakdown
from ..business_module_base import utc_now

router = APIRouter(prefix="/api/v1/workspace", tags=["Business Suite - Workspace"])


def _ws_reducers() -> Dict[str, Any]:
    def created(state, eid, payload, _evt):
        state[eid] = payload

    def updated(state, eid, payload, _evt):
        if eid in state:
            state[eid].update(payload)

    def member_added(state, eid, payload, _evt):
        if eid in state:
            members = state[eid].setdefault("members", [])
            if payload.get("member") and payload["member"] not in members:
                members.append(payload["member"])
            state[eid]["updated_at"] = payload.get("at", utc_now())

    def channel_added(state, eid, payload, _evt):
        if eid in state:
            state[eid].setdefault("channels", []).append(payload.get("channel", {}))
            state[eid]["updated_at"] = payload.get("at", utc_now())

    return {
        "WORKSPACE_CREATED": created,
        "WORKSPACE_UPDATED": updated,
        "WORKSPACE_MEMBER_ADDED": member_added,
        "WORKSPACE_CHANNEL_ADDED": channel_added,
    }


_WORKSPACES = EntityStore(
    "ws_workspace", id_prefix="WSP", entity_key="workspace_id",
    created_action="WORKSPACE_CREATED", updated_action="WORKSPACE_UPDATED",
    extra_reducers=_ws_reducers(),
)
_DOCS = EntityStore(
    "ws_document", id_prefix="DOC", entity_key="document_id",
    created_action="DOCUMENT_CREATED", updated_action="DOCUMENT_UPDATED",
)
_TASKS = EntityStore(
    "ws_task", id_prefix="WTK", entity_key="task_id",
    created_action="WS_TASK_CREATED", updated_action="WS_TASK_UPDATED",
)


class WorkspaceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)
    owner: str = Field(..., min_length=2, max_length=160)
    visibility: str = Field(default="private", description="private|team|public")


class MemberAdd(BaseModel):
    member: str = Field(..., min_length=3, max_length=254)
    role: str = Field(default="member", description="owner|admin|member|guest")


class ChannelAdd(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    topic: str = Field(default="", max_length=200)


class DocumentCreate(BaseModel):
    workspace_id: str
    title: str = Field(..., min_length=2, max_length=200)
    body: str = Field(default="", max_length=20000)
    author: str = Field(..., min_length=2, max_length=160)


class WsTaskCreate(BaseModel):
    workspace_id: str
    title: str = Field(..., min_length=2, max_length=200)
    assignee: str = Field(default="", max_length=160)
    due_date: Optional[str] = None


@router.get("/health")
def workspace_health() -> Dict[str, Any]:
    return module_health("ws_workspace", "workspace", _WORKSPACES.count())


@router.post("/workspaces")
def create_workspace(req: WorkspaceCreate) -> Dict[str, Any]:
    data = req.model_dump()
    data.update({"members": [req.owner], "channels": [{"name": "general", "topic": ""}]})
    return _WORKSPACES.create(data)


@router.get("/workspaces")
def list_workspaces(visibility: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _WORKSPACES.list(filters={"visibility": visibility})
    return {"total": len(items), "workspaces": items}


@router.get("/workspaces/{workspace_id}")
def get_workspace(workspace_id: str) -> Dict[str, Any]:
    return _WORKSPACES.get(workspace_id)


@router.post("/workspaces/{workspace_id}/members")
def add_member(workspace_id: str, req: MemberAdd) -> Dict[str, Any]:
    _WORKSPACES.get(workspace_id)
    _WORKSPACES.emit("WORKSPACE_MEMBER_ADDED", workspace_id,
                     {"member": req.member, "role": req.role, "at": utc_now()})
    return _WORKSPACES.get(workspace_id)


@router.post("/workspaces/{workspace_id}/channels")
def add_channel(workspace_id: str, req: ChannelAdd) -> Dict[str, Any]:
    _WORKSPACES.get(workspace_id)
    _WORKSPACES.emit("WORKSPACE_CHANNEL_ADDED", workspace_id,
                     {"channel": req.model_dump(), "at": utc_now()})
    return _WORKSPACES.get(workspace_id)


@router.post("/documents")
def create_document(req: DocumentCreate) -> Dict[str, Any]:
    _WORKSPACES.get(req.workspace_id)
    return _DOCS.create(req.model_dump())


@router.get("/documents")
def list_documents(workspace_id: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _DOCS.list(filters={"workspace_id": workspace_id})
    return {"total": len(items), "documents": items}


@router.post("/tasks")
def create_ws_task(req: WsTaskCreate) -> Dict[str, Any]:
    _WORKSPACES.get(req.workspace_id)
    data = req.model_dump()
    data["status"] = "todo"
    return _TASKS.create(data)


@router.get("/tasks")
def list_ws_tasks(workspace_id: Optional[str] = Query(default=None),
                  status: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _TASKS.list(filters={"workspace_id": workspace_id, "status": status})
    return {"total": len(items), "tasks": items}


@router.post("/tasks/{task_id}/status")
def set_ws_task_status(task_id: str, status: str = Query(...)) -> Dict[str, Any]:
    if status not in ("todo", "in_progress", "blocked", "done"):
        raise HTTPException(status_code=422, detail="invalid status")
    return _TASKS.update(task_id, {"status": status})


@router.get("/dashboard")
def workspace_dashboard() -> Dict[str, Any]:
    workspaces = _WORKSPACES.list()
    tasks = _TASKS.list()
    return {
        "workspaces_total": len(workspaces),
        "by_visibility": status_breakdown(workspaces, "visibility"),
        "documents_total": _DOCS.count(),
        "tasks_total": len(tasks),
        "tasks_by_status": status_breakdown(tasks),
        "members_total": sum(len(w.get("members", [])) for w in workspaces),
        "timestamp": utc_now(),
    }
