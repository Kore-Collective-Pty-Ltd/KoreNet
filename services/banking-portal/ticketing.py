"""
KoreNet Banking Portal — Ticketing
===================================

Thin CRUD layer over the CRM portal's ticket store. Adds:
  - Workflow states: open / triage / in_progress / escalated / resolved
  - SLA timers computed at read time
  - Teams hand-off (POST a card to the appropriate channel via Graph API)

Endpoints:
  GET    /api/tickets                — list (filter ?kore_id, ?status)
  POST   /api/tickets                — create
  GET    /api/tickets/<id>           — detail
  PATCH  /api/tickets/<id>           — update status / assignee / comment
  POST   /api/tickets/<id>/handoff   — Teams hand-off
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Dict

from flask import Blueprint, jsonify, request
from graph_client import _CHANNELS, _TEAM_ID, _graph
from integration_registry import integration
from sovereign_stack import audit_anchor, enforce_omega_full

log = logging.getLogger("banking-portal.tickets")

bp = Blueprint("ticketing", __name__, url_prefix="/api/tickets")


_STATUSES = ("open", "triage", "in_progress", "escalated", "resolved")

# Per-status SLA budget in seconds (informational; CRM-portal is the
# source of truth for actual SLA breach detection).
_SLA = {
    "open": 2 * 3600,
    "triage": 8 * 3600,
    "in_progress": 24 * 3600,
    "escalated": 48 * 3600,
}


def _corr() -> str:
    return request.headers.get("X-Correlation-ID", "") or str(uuid.uuid4())


def _enrich_sla(ticket: Dict[str, Any]) -> Dict[str, Any]:
    """Compute SLA remaining/breached for a ticket dict."""
    status = ticket.get("status", "open")
    created = ticket.get("created_ts", 0)
    budget = _SLA.get(status, 0)
    elapsed = max(0, int(time.time()) - int(created)) if created else 0
    ticket["sla"] = {
        "status_budget_sec": budget,
        "elapsed_sec": elapsed,
        "remaining_sec": max(0, budget - elapsed) if budget else 0,
        "breached": (elapsed > budget) if budget else False,
    }
    return ticket


@bp.route("", methods=["GET"])
@enforce_omega_full("LICK")
def list_tickets():
    params = {}
    for k in ("kore_id", "status", "assignee", "limit"):
        v = request.args.get(k)
        if v:
            params[k] = v
    result = integration.get(
        "crm-portal", "/api/tickets", params=params, correlation_id=_corr()
    )
    if result.get("status") == "ok":
        items = (result.get("data") or {}).get("tickets") or []
        for t in items:
            _enrich_sla(t)
    return jsonify(result)


@bp.route("", methods=["POST"])
@enforce_omega_full("LICK")
def create_ticket():
    corr = _corr()
    body = request.get_json(silent=True) or {}
    if not body.get("kore_id") or not body.get("subject"):
        return jsonify({"error": "kore_id and subject required"}), 400
    body.setdefault("status", "open")
    body.setdefault("created_ts", int(time.time()))
    if body["status"] not in _STATUSES:
        return jsonify({"error": "invalid status", "allowed": list(_STATUSES)}), 400
    result = integration.post(
        "crm-portal", "/api/tickets", body, correlation_id=corr, kore_id=body["kore_id"]
    )
    audit_anchor.write(
        "ticket_create",
        {"request": body, "result": result.get("status")},
        correlation_id=corr,
        kore_id=body["kore_id"],
    )
    return jsonify(result)


@bp.route("/<ticket_id>", methods=["GET"])
@enforce_omega_full("LICK")
def get_ticket(ticket_id: str):
    result = integration.get(
        "crm-portal", f"/api/tickets/{ticket_id}", correlation_id=_corr()
    )
    if result.get("status") == "ok":
        ticket = (result.get("data") or {}).get("ticket")
        if ticket:
            _enrich_sla(ticket)
    return jsonify(result)


@bp.route("/<ticket_id>", methods=["PATCH"])
@enforce_omega_full("LICK")
def update_ticket(ticket_id: str):
    corr = _corr()
    body = request.get_json(silent=True) or {}
    if "status" in body and body["status"] not in _STATUSES:
        return jsonify({"error": "invalid status", "allowed": list(_STATUSES)}), 400
    result = integration.post(
        "crm-portal", f"/api/tickets/{ticket_id}/update", body, correlation_id=corr
    )
    audit_anchor.write(
        "ticket_update",
        {"ticket_id": ticket_id, "update": body, "result": result.get("status")},
        correlation_id=corr,
    )
    return jsonify(result)


@bp.route("/<ticket_id>/handoff", methods=["POST"])
@enforce_omega_full("LICK", "SENTINEL")
def handoff(ticket_id: str):
    """Hand off a ticket to a Teams channel for triage/escalation."""
    corr = _corr()
    body = request.get_json(silent=True) or {}
    channel = body.get("channel", "ops")
    channel_id = _CHANNELS.get(channel, "")
    if not (_TEAM_ID and channel_id):
        return (
            jsonify(
                {
                    "status": "absent",
                    "reason": f"TEAMS_TEAM_ID or channel '{channel}' not configured",
                }
            ),
            412,
        )

    ticket_res = integration.get(
        "crm-portal", f"/api/tickets/{ticket_id}", correlation_id=corr
    )
    if ticket_res.get("status") != "ok":
        return jsonify({"error": "ticket lookup failed", "detail": ticket_res}), 404
    ticket = (ticket_res.get("data") or {}).get("ticket") or {}

    card_html = (
        f"<h3>Ticket #{ticket_id} — {ticket.get('subject','(no subject)')}</h3>"
        f"<p><b>Status:</b> {ticket.get('status','?')} &nbsp; <b>KoreId:</b> {ticket.get('kore_id','?')}</p>"
        f"<p>{ticket.get('description','(no description)')}</p>"
        f"<p><a href=\"https://korebank.korenet.cloud/customer/{ticket.get('kore_id','')}\">Open 360</a></p>"
    )
    graph_result = _graph(
        "POST",
        f"/teams/{_TEAM_ID}/channels/{channel_id}/messages",
        {"body": {"contentType": "html", "content": card_html}},
    )
    audit_anchor.write(
        "ticket_handoff",
        {
            "ticket_id": ticket_id,
            "channel": channel,
            "graph_result": graph_result.get("status"),
        },
        correlation_id=corr,
    )
    return jsonify(
        {
            "ticket_id": ticket_id,
            "channel": channel,
            "graph": graph_result,
            "correlation_id": corr,
        }
    )


__all__ = ["bp"]
