"""Ticketing module - service-desk tickets with SLA, priority, comments, assignment.

Event-sourced: ticket creation, status changes, assignment, comments and
resolution are immutable sealed events fanned out to the Service Bus. SLA due
times are computed from priority at creation and breach flags are derived live.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .core import EntityStore, module_health, status_breakdown
from ..business_module_base import utc_now

router = APIRouter(prefix="/api/v1/ticketing", tags=["Business Suite - Ticketing"])

_SLA_HOURS = {"critical": 4, "high": 8, "medium": 24, "low": 72}


def _ticket_reducers() -> Dict[str, Any]:
    def created(state, eid, payload, _evt):
        state[eid] = payload

    def updated(state, eid, payload, _evt):
        if eid in state:
            state[eid].update(payload)

    def commented(state, eid, payload, _evt):
        if eid in state:
            state[eid].setdefault("comments", []).append(payload.get("comment", {}))
            state[eid]["updated_at"] = payload.get("at", utc_now())

    return {
        "TICKET_CREATED": created,
        "TICKET_UPDATED": updated,
        "TICKET_COMMENTED": commented,
    }


_TICKETS = EntityStore(
    "ticketing_ticket", id_prefix="TKT", entity_key="ticket_id",
    created_action="TICKET_CREATED", updated_action="TICKET_UPDATED",
    extra_reducers=_ticket_reducers(),
)


class TicketCreate(BaseModel):
    subject: str = Field(..., min_length=2, max_length=200)
    description: str = Field(default="", max_length=4000)
    requester: str = Field(..., min_length=2, max_length=160)
    priority: str = Field(default="medium", description="critical|high|medium|low")
    category: str = Field(default="general", max_length=80)
    assignee: str = Field(default="", max_length=160)


class TicketUpdate(BaseModel):
    status: Optional[str] = Field(default=None, description="open|in_progress|on_hold|resolved|closed")
    priority: Optional[str] = None
    assignee: Optional[str] = None
    category: Optional[str] = None


class Comment(BaseModel):
    author: str = Field(..., min_length=2)
    body: str = Field(..., min_length=1, max_length=4000)
    internal: bool = False


def _sla_due(priority: str, created_at: str) -> str:
    hours = _SLA_HOURS.get(priority.lower(), 24)
    try:
        base = datetime.fromisoformat(created_at)
    except Exception:
        base = datetime.now(timezone.utc)
    return (base + timedelta(hours=hours)).isoformat()


def _annotate_sla(ticket: Dict[str, Any]) -> Dict[str, Any]:
    due = ticket.get("sla_due")
    breached = False
    if due and ticket.get("status") not in ("resolved", "closed"):
        try:
            breached = datetime.now(timezone.utc) > datetime.fromisoformat(due)
        except Exception:
            breached = False
    return {**ticket, "sla_breached": breached}


@router.get("/health")
def ticketing_health() -> Dict[str, Any]:
    return module_health("ticketing_ticket", "ticketing", _TICKETS.count())


@router.post("/tickets")
def create_ticket(req: TicketCreate) -> Dict[str, Any]:
    if req.priority.lower() not in _SLA_HOURS:
        raise HTTPException(status_code=422, detail=f"priority must be one of {list(_SLA_HOURS)}")
    now = utc_now()
    data = req.model_dump()
    data.update({
        "status": "open", "comments": [], "created_at": now,
        "sla_due": _sla_due(req.priority, now),
    })
    return _TICKETS.create(data, alert=req.priority.lower() in ("critical", "high"))


@router.get("/tickets")
def list_tickets(status: Optional[str] = Query(default=None),
                 priority: Optional[str] = Query(default=None),
                 assignee: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _TICKETS.list(filters={"status": status, "priority": priority, "assignee": assignee})
    items = [_annotate_sla(t) for t in items]
    return {"total": len(items), "tickets": items}


@router.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: str) -> Dict[str, Any]:
    return _annotate_sla(_TICKETS.get(ticket_id))


@router.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: str, req: TicketUpdate) -> Dict[str, Any]:
    updates = req.model_dump(exclude_none=True)
    if updates.get("status") in ("resolved", "closed"):
        updates["resolved_at"] = utc_now()
    return _TICKETS.update(ticket_id, updates, alert=updates.get("status") == "resolved")


@router.post("/tickets/{ticket_id}/assign")
def assign_ticket(ticket_id: str, assignee: str = Query(...)) -> Dict[str, Any]:
    return _TICKETS.update(ticket_id, {"assignee": assignee, "status": "in_progress"})


@router.post("/tickets/{ticket_id}/comments")
def add_comment(ticket_id: str, req: Comment) -> Dict[str, Any]:
    _TICKETS.get(ticket_id)
    comment = {**req.model_dump(), "at": utc_now()}
    _TICKETS.emit("TICKET_COMMENTED", ticket_id, {"comment": comment, "at": comment["at"]})
    return comment


@router.get("/dashboard")
def ticketing_dashboard() -> Dict[str, Any]:
    tickets = [_annotate_sla(t) for t in _TICKETS.list()]
    open_tickets = [t for t in tickets if t.get("status") not in ("resolved", "closed")]
    return {
        "tickets_total": len(tickets),
        "open_total": len(open_tickets),
        "by_status": status_breakdown(tickets),
        "by_priority": status_breakdown(tickets, "priority"),
        "by_category": status_breakdown(tickets, "category"),
        "sla_breached": len([t for t in tickets if t.get("sla_breached")]),
        "timestamp": utc_now(),
    }
