"""Intranet module - announcements, knowledge documents and spaces.

Company intranet: pinned/published announcements, a knowledge base of documents
organised by space, with view tracking. Event-sourced and fanned out so other
modules (e.g. Teams alerting) can react to high-visibility publications.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .core import EntityStore, module_health, status_breakdown
from ..business_module_base import utc_now

router = APIRouter(prefix="/api/v1/intranet", tags=["Business Suite - Intranet"])


def _doc_reducers() -> Dict[str, Any]:
    def created(state, eid, payload, _evt):
        state[eid] = payload

    def updated(state, eid, payload, _evt):
        if eid in state:
            state[eid].update(payload)

    def viewed(state, eid, payload, _evt):
        if eid in state:
            state[eid]["views"] = int(state[eid].get("views", 0)) + 1

    return {
        "DOCUMENT_PUBLISHED": created,
        "DOCUMENT_UPDATED": updated,
        "DOCUMENT_VIEWED": viewed,
    }


_ANNOUNCEMENTS = EntityStore(
    "intranet_announcement", id_prefix="ANN", entity_key="announcement_id",
    created_action="ANNOUNCEMENT_PUBLISHED", updated_action="ANNOUNCEMENT_UPDATED",
    deleted_action="ANNOUNCEMENT_ARCHIVED",
)
_DOCUMENTS = EntityStore(
    "intranet_document", id_prefix="KB", entity_key="document_id",
    created_action="DOCUMENT_PUBLISHED", updated_action="DOCUMENT_UPDATED",
    extra_reducers=_doc_reducers(),
)
_SPACES = EntityStore(
    "intranet_space", id_prefix="SPC", entity_key="space_id",
    created_action="SPACE_CREATED", updated_action="SPACE_UPDATED",
)


class AnnouncementCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    body: str = Field(..., min_length=1, max_length=20000)
    author: str = Field(..., min_length=2, max_length=160)
    audience: str = Field(default="all", description="all|department|space")
    pinned: bool = False


class DocumentCreate(BaseModel):
    space_id: Optional[str] = None
    title: str = Field(..., min_length=2, max_length=200)
    body: str = Field(default="", max_length=50000)
    author: str = Field(..., min_length=2, max_length=160)
    tags: List[str] = Field(default_factory=list)


class SpaceCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=1000)


@router.get("/health")
def intranet_health() -> Dict[str, Any]:
    return module_health("intranet_announcement", "intranet", _ANNOUNCEMENTS.count())


# ?? Announcements ?????????????????????????????????????????????????????????????
@router.post("/announcements")
def publish_announcement(req: AnnouncementCreate) -> Dict[str, Any]:
    data = req.model_dump()
    data["status"] = "published"
    return _ANNOUNCEMENTS.create(data, alert=req.pinned)


@router.get("/announcements")
def list_announcements(pinned: Optional[bool] = Query(default=None)) -> Dict[str, Any]:
    items = _ANNOUNCEMENTS.list()
    if pinned is not None:
        items = [a for a in items if bool(a.get("pinned")) == pinned]
    items.sort(key=lambda a: (not a.get("pinned"), ), reverse=False)
    return {"total": len(items), "announcements": items}


@router.post("/announcements/{announcement_id}/pin")
def pin_announcement(announcement_id: str, pinned: bool = Query(default=True)) -> Dict[str, Any]:
    return _ANNOUNCEMENTS.update(announcement_id, {"pinned": pinned})


@router.delete("/announcements/{announcement_id}")
def archive_announcement(announcement_id: str) -> Dict[str, Any]:
    return _ANNOUNCEMENTS.delete(announcement_id)


# ?? Spaces + knowledge documents ??????????????????????????????????????????????
@router.post("/spaces")
def create_space(req: SpaceCreate) -> Dict[str, Any]:
    return _SPACES.create(req.model_dump())


@router.get("/spaces")
def list_spaces() -> Dict[str, Any]:
    items = _SPACES.list()
    return {"total": len(items), "spaces": items}


@router.post("/documents")
def publish_document(req: DocumentCreate) -> Dict[str, Any]:
    if req.space_id:
        _SPACES.get(req.space_id)
    data = req.model_dump()
    data.update({"status": "published", "views": 0})
    return _DOCUMENTS.create(data)


@router.get("/documents")
def list_documents(space_id: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _DOCUMENTS.list(filters={"space_id": space_id})
    return {"total": len(items), "documents": items}


@router.get("/documents/{document_id}")
def read_document(document_id: str) -> Dict[str, Any]:
    doc = _DOCUMENTS.get(document_id)
    _DOCUMENTS.emit("DOCUMENT_VIEWED", document_id, {"at": utc_now()}, seal=False)
    return doc


@router.get("/dashboard")
def intranet_dashboard() -> Dict[str, Any]:
    announcements = _ANNOUNCEMENTS.list()
    documents = _DOCUMENTS.list()
    return {
        "announcements_total": len(announcements),
        "pinned": len([a for a in announcements if a.get("pinned")]),
        "spaces_total": _SPACES.count(),
        "documents_total": len(documents),
        "total_views": sum(int(d.get("views", 0)) for d in documents),
        "by_audience": status_breakdown(announcements, "audience"),
        "timestamp": utc_now(),
    }
