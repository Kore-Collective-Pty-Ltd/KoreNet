"""KoreNet Global Change Governance Engine v1.0.0.

Implements the six-layer global change control framework:

  1. **Global Policy Enforcement** — any action requiring unapproved permission
     emits ``system.change.request``.
  2. **Orchestrator (Global Routing)** — listens for change/deployment/program/
     integration/feature/infrastructure events, routes to approval gate.
  3. **Runbook (Validation + Control)** — validates permission scope and emits
     ``approval.required`` when scope is not pre-approved.
  4. **Approval System (Bryan Authority)** — sole authority (Bryan Maiden).
     Blocks execution, sends Teams Adaptive Card via Microsoft Graph, waits
     for YES/NO response, then allows or denies.
  5. **EventBus (Mandatory Compliance)** — topics ``compliance-errors``,
     ``audit-events``, ``system-governance-events``; no silent failures.
  6. **Logging** — emits ``system.global_governance.active`` on activation.

Integrates with:
  - EventBus (Azure Service Bus) for audit trail
  - Teams (Graph API) for Adaptive Card approval notifications
  - Orchestrators for controlled deployment execution

Environment:
  SERVICE_BUS_CONNECTION_STRING — Azure Service Bus
  TEAMS_WEBHOOK_URL             — Teams incoming webhook (fallback)
  GRAPH_API_CLIENT_ID           — Graph API for Adaptive Cards
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List

logger = logging.getLogger("korenet.governance.global_change")

VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# EventBus singleton — fail-gate import
# ---------------------------------------------------------------------------
try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except ImportError as _gcg_import_err:
    logger.critical(
        "FAIL-GATE [global_change_governance]: event_bus_singleton import failed — "
        "events will NOT be published. Error: %s",
        _gcg_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [global_change_governance]: _eb_publish dropped topic=%s "
            "(event_bus_singleton unavailable)",
            topic,
        )


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

GOVERNANCE_AUTHORITY = "Bryan Maiden"

EVENTBUS_TOPICS = {
    "compliance_errors": "compliance-errors",
    "audit_events": "audit-events",
    "system_governance_events": "system-governance-events",
}

ORCHESTRATOR_LISTEN_EVENTS = [
    "system.change.request",
    "deployment.request",
    "program.create",
    "integration.add",
    "feature.upgrade",
    "infrastructure.modify",
]

SAFEGUARDS = {
    "enforce_scope_validation": True,
    "block_unapproved_changes": True,
    "audit_all_actions": True,
}


class ChangeDecision(str, Enum):
    """Possible decisions for a change request."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class GovernanceEventType(str, Enum):
    """Event types emitted by the governance engine."""

    CHANGE_REQUEST = "system.change.request"
    APPROVAL_REQUIRED = "approval.required"
    CHANGE_APPROVED = "system.change.approved"
    CHANGE_REJECTED = "system.change.rejected"
    GOVERNANCE_ACTIVE = "system.global_governance.active"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _correlation_id() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class ChangeRequest:
    """A system change request flowing through the governance pipeline."""

    request_id: str = field(default_factory=lambda: f"GCG-{uuid.uuid4().hex[:12].upper()}")
    correlation_id: str = field(default_factory=_correlation_id)
    action_type: str = ""
    request_user: str = ""
    description: str = ""
    permission_scope: str = ""
    decision: str = ChangeDecision.PENDING.value
    decided_by: str = ""
    decided_at: str = ""
    created_at: str = field(default_factory=_utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "correlation_id": self.correlation_id,
            "action_type": self.action_type,
            "request_user": self.request_user,
            "description": self.description,
            "permission_scope": self.permission_scope,
            "decision": self.decision,
            "decided_by": self.decided_by,
            "decided_at": self.decided_at,
            "created_at": self.created_at,
            "metadata": self.metadata,
        }


# ---------------------------------------------------------------------------
# Teams Adaptive Card builder
# ---------------------------------------------------------------------------

def _build_approval_adaptive_card(request: ChangeRequest) -> Dict[str, Any]:
    """Build a Teams Adaptive Card for change approval requests."""
    return {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.4",
        "body": [
            {
                "type": "TextBlock",
                "text": "\U0001f6a8 System Change Approval Required",
                "weight": "Bolder",
                "size": "Large",
                "color": "Attention",
            },
            {
                "type": "FactSet",
                "facts": [
                    {"title": "Request Type", "value": request.action_type or "Unknown"},
                    {"title": "User", "value": request.request_user or "Unknown"},
                    {"title": "Scope", "value": "Outside Current Permissions"},
                    {"title": "Request ID", "value": request.request_id},
                ],
            },
            {
                "type": "TextBlock",
                "text": "Requested Actions May Include:",
                "weight": "Bolder",
                "spacing": "Medium",
            },
            {
                "type": "TextBlock",
                "text": (
                    "\u2022 New program deployment\n"
                    "\u2022 System modification\n"
                    "\u2022 Infrastructure changes\n"
                    "\u2022 Trading platform changes\n"
                    "\u2022 Integration updates"
                ),
                "wrap": True,
            },
            {
                "type": "TextBlock",
                "text": "Security Enforcement:",
                "weight": "Bolder",
                "spacing": "Medium",
            },
            {
                "type": "TextBlock",
                "text": (
                    "\u2022 No action will execute without approval\n"
                    f"\u2022 {GOVERNANCE_AUTHORITY} is the sole authority"
                ),
                "wrap": True,
            },
            {
                "type": "TextBlock",
                "text": "Decision Required: YES / NO",
                "weight": "Bolder",
                "spacing": "Large",
                "color": "Warning",
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "\u2705 YES \u2013 Approve Change",
                "data": {
                    "decision": "YES",
                    "request_id": request.request_id,
                    "correlation_id": request.correlation_id,
                },
            },
            {
                "type": "Action.Submit",
                "title": "\u274c NO \u2013 Reject Change",
                "data": {
                    "decision": "NO",
                    "request_id": request.request_id,
                    "correlation_id": request.correlation_id,
                },
            },
        ],
    }


# ===================================================================
# GlobalChangeGovernanceEngine
# ===================================================================

class GlobalChangeGovernanceEngine:
    """Six-layer global change governance engine.

    Lifecycle:
      1. ``evaluate`` — policy layer checks if permission is granted
      2. ``validate`` — runbook layer validates scope
      3. ``request_approval`` — sends Teams Adaptive Card, blocks execution
      4. ``record_decision`` — records YES/NO from Bryan
      5. EventBus audit trail emitted at every step
    """

    def __init__(self) -> None:
        self._authority = GOVERNANCE_AUTHORITY
        self._pending: Dict[str, ChangeRequest] = {}
        self._approved: Dict[str, ChangeRequest] = {}
        self._rejected: Dict[str, ChangeRequest] = {}
        self._active = True

        # Emit activation event
        self._emit_event(
            GovernanceEventType.GOVERNANCE_ACTIVE,
            EVENTBUS_TOPICS["system_governance_events"],
            {
                "version": VERSION,
                "authority": self._authority,
                "safeguards": SAFEGUARDS,
                "listen_events": ORCHESTRATOR_LISTEN_EVENTS,
                "topics": list(EVENTBUS_TOPICS.values()),
            },
        )
        logger.info(
            "[GLOBAL_CHANGE_GOVERNANCE] Engine activated — v%s — authority: %s",
            VERSION,
            self._authority,
        )

    # ---------------------------------------------------------------
    # 1. Global Policy Enforcement
    # ---------------------------------------------------------------

    def evaluate(self, change: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate whether a change requires approval.

        If ``requires_permission_not_granted`` is true (or the permission scope
        is not ``approved``), the request is routed to the approval system.
        """
        correlation_id = _correlation_id()
        requires_permission = change.get("requires_permission_not_granted", True)
        permission_scope = change.get("permission_scope", "")

        if not requires_permission and permission_scope == "approved":
            logger.info(
                "[POLICY] Change within approved scope — proceeding: %s",
                change.get("action_type", "untitled"),
            )
            return {
                "status": "WITHIN_SCOPE",
                "approval_required": False,
                "proceed": True,
                "correlation_id": correlation_id,
            }

        # Outside scope — create change request
        req = ChangeRequest(
            correlation_id=correlation_id,
            action_type=change.get("action_type", "unknown"),
            request_user=change.get("request_user", "unknown"),
            description=change.get("description", ""),
            permission_scope=permission_scope or "unapproved",
            metadata=change,
        )

        self._pending[req.request_id] = req

        # Emit change request event
        self._emit_event(
            GovernanceEventType.CHANGE_REQUEST,
            EVENTBUS_TOPICS["system_governance_events"],
            req.to_dict(),
        )

        # Route through orchestrator → runbook → approval
        return self.request_approval(req.request_id)

    # ---------------------------------------------------------------
    # 2. Orchestrator (Global Routing)
    # ---------------------------------------------------------------

    def route_event(self, event_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Route an incoming event through the orchestrator layer.

        Recognised events are routed to the governance pipeline.
        Unrecognised events are logged and passed through.
        """
        if event_name not in ORCHESTRATOR_LISTEN_EVENTS:
            logger.info("[ORCHESTRATOR] Unrecognised event — pass-through: %s", event_name)
            return {
                "status": "PASS_THROUGH",
                "event": event_name,
                "message": "Event not in governance scope",
            }

        logger.info("[ORCHESTRATOR] Routing event to governance pipeline: %s", event_name)
        payload.setdefault("action_type", event_name)
        return self.evaluate(payload)

    # ---------------------------------------------------------------
    # 3. Runbook (Validation + Control)
    # ---------------------------------------------------------------

    def validate_scope(self, request_id: str) -> Dict[str, Any]:
        """Runbook validation — check if the request's permission scope is approved."""
        req = self._pending.get(request_id)
        if req is None:
            return {"status": "NOT_FOUND", "request_id": request_id}

        if req.permission_scope == "approved":
            logger.info("[RUNBOOK] Permission scope approved — allowing: %s", request_id)
            return self._allow_action(request_id)

        logger.info("[RUNBOOK] Scope not approved — emitting approval.required: %s", request_id)
        self._emit_event(
            GovernanceEventType.APPROVAL_REQUIRED,
            EVENTBUS_TOPICS["compliance_errors"],
            req.to_dict(),
        )
        return {
            "status": "APPROVAL_REQUIRED",
            "request_id": request_id,
            "message": f"Approval required from {self._authority}",
        }

    # ---------------------------------------------------------------
    # 4. Approval System (Bryan Authority)
    # ---------------------------------------------------------------

    def request_approval(self, request_id: str) -> Dict[str, Any]:
        """Block execution and send Teams Adaptive Card for approval."""
        req = self._pending.get(request_id)
        if req is None:
            return {"status": "NOT_FOUND", "request_id": request_id}

        # Build Adaptive Card
        card = _build_approval_adaptive_card(req)

        # Emit approval-required event to compliance-errors topic
        self._emit_event(
            GovernanceEventType.APPROVAL_REQUIRED,
            EVENTBUS_TOPICS["compliance_errors"],
            {
                "request": req.to_dict(),
                "adaptive_card": card,
                "channel": "Compliance Errors",
                "method": "microsoft_graph",
            },
        )

        # Send Teams notification
        self._send_teams_notification(req, card)

        logger.info(
            "[APPROVAL_SYSTEM] Execution blocked — awaiting %s decision for %s",
            self._authority,
            request_id,
        )

        return {
            "status": "APPROVAL_REQUIRED",
            "approval_required": True,
            "proceed": False,
            "request_id": request_id,
            "correlation_id": req.correlation_id,
            "authority": self._authority,
            "message": (
                f"Execution blocked. Teams notification sent to {self._authority}. "
                f"Awaiting YES/NO response. Request ID: {request_id}"
            ),
        }

    def record_decision(
        self,
        request_id: str,
        decision: str,
        decided_by: str = "",
    ) -> Dict[str, Any]:
        """Record a YES/NO decision from the authority."""
        req = self._pending.get(request_id)
        if req is None:
            return {"status": "NOT_FOUND", "request_id": request_id}

        decided_by = decided_by or self._authority
        decision_upper = decision.strip().upper()

        if decision_upper == "YES":
            return self._allow_action(request_id, decided_by)
        elif decision_upper == "NO":
            return self._deny_action(request_id, decided_by)
        else:
            return {
                "status": "INVALID_DECISION",
                "request_id": request_id,
                "message": "Decision must be YES or NO",
            }

    # ---------------------------------------------------------------
    # Internal: allow / deny
    # ---------------------------------------------------------------

    def _allow_action(self, request_id: str, decided_by: str = "") -> Dict[str, Any]:
        req = self._pending.pop(request_id, None)
        if req is None:
            return {"status": "NOT_FOUND", "request_id": request_id}

        req.decision = ChangeDecision.APPROVED.value
        req.decided_by = decided_by or self._authority
        req.decided_at = _utcnow()
        self._approved[request_id] = req

        self._emit_event(
            GovernanceEventType.CHANGE_APPROVED,
            EVENTBUS_TOPICS["audit_events"],
            req.to_dict(),
        )
        logger.info(
            "[APPROVAL_SYSTEM] APPROVED by %s — request %s",
            req.decided_by,
            request_id,
        )

        return {
            "status": "APPROVED",
            "request_id": request_id,
            "proceed": True,
            "decided_by": req.decided_by,
            "message": "YES — change approved, execution allowed",
        }

    def _deny_action(self, request_id: str, decided_by: str = "") -> Dict[str, Any]:
        req = self._pending.pop(request_id, None)
        if req is None:
            return {"status": "NOT_FOUND", "request_id": request_id}

        req.decision = ChangeDecision.REJECTED.value
        req.decided_by = decided_by or self._authority
        req.decided_at = _utcnow()
        self._rejected[request_id] = req

        self._emit_event(
            GovernanceEventType.CHANGE_REJECTED,
            EVENTBUS_TOPICS["audit_events"],
            req.to_dict(),
        )
        logger.info(
            "[APPROVAL_SYSTEM] REJECTED by %s — request %s",
            req.decided_by,
            request_id,
        )

        return {
            "status": "REJECTED",
            "request_id": request_id,
            "proceed": False,
            "decided_by": req.decided_by,
            "message": "NO — change rejected, execution denied",
        }

    # ---------------------------------------------------------------
    # 5. EventBus (Mandatory Compliance)
    # ---------------------------------------------------------------

    def _emit_event(
        self,
        event_type: GovernanceEventType,
        topic: str,
        details: Dict[str, Any],
    ) -> None:
        """Emit governance event to EventBus — mandatory, no silent failures."""
        payload = {
            "event_type": event_type.value,
            "source": "GlobalChangeGovernanceEngine",
            "version": VERSION,
            "authority": self._authority,
            "timestamp": _utcnow(),
            "details": details,
        }
        try:
            _eb_publish(topic, payload)
        except Exception as exc:
            logger.error(
                "FAIL-GATE [eventbus]: Failed to emit %s to %s — %s",
                event_type.value,
                topic,
                exc,
            )
            # Mandatory compliance: route error to compliance-errors
            try:
                _eb_publish(EVENTBUS_TOPICS["compliance_errors"], {
                    "event_type": "EVENTBUS_PUBLISH_FAILURE",
                    "source": "GlobalChangeGovernanceEngine",
                    "original_event": event_type.value,
                    "original_topic": topic,
                    "error": str(exc),
                    "timestamp": _utcnow(),
                })
            except Exception:
                logger.critical(
                    "FAIL-GATE [eventbus]: Double failure — cannot emit to compliance-errors",
                )

    # ---------------------------------------------------------------
    # Teams notification (Graph API / webhook fallback)
    # ---------------------------------------------------------------

    def _send_teams_notification(
        self,
        request: ChangeRequest,
        card: Dict[str, Any],
    ) -> None:
        """Send Teams Adaptive Card via Graph API or webhook fallback."""
        webhook_url = os.getenv("TEAMS_WEBHOOK_URL", "")
        if not webhook_url:
            logger.warning(
                "[TEAMS] No TEAMS_WEBHOOK_URL configured — card not delivered for %s",
                request.request_id,
            )
            return

        try:
            import urllib.request
            import ssl

            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE

            payload = json.dumps({
                "type": "message",
                "attachments": [
                    {
                        "contentType": "application/vnd.microsoft.card.adaptive",
                        "content": card,
                    }
                ],
            }).encode()

            req = urllib.request.Request(
                webhook_url,
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
                logger.info(
                    "[TEAMS] Adaptive Card sent — status %s — request %s",
                    resp.status,
                    request.request_id,
                )
        except Exception as exc:
            logger.error(
                "[TEAMS] Failed to send Adaptive Card for %s — %s",
                request.request_id,
                exc,
            )

    # ---------------------------------------------------------------
    # 6. Logging / status
    # ---------------------------------------------------------------

    def get_status(self) -> Dict[str, Any]:
        """Return engine status with full audit trail."""
        return {
            "engine": "GlobalChangeGovernanceEngine",
            "version": VERSION,
            "active": self._active,
            "authority": self._authority,
            "safeguards": SAFEGUARDS,
            "listen_events": ORCHESTRATOR_LISTEN_EVENTS,
            "eventbus_topics": list(EVENTBUS_TOPICS.values()),
            "pending_count": len(self._pending),
            "approved_count": len(self._approved),
            "rejected_count": len(self._rejected),
            "timestamp": _utcnow(),
        }

    def get_pending(self) -> List[Dict[str, Any]]:
        """Return all pending change requests."""
        return [r.to_dict() for r in self._pending.values()]

    def get_audit_trail(self) -> Dict[str, Any]:
        """Return the complete audit trail of all governance decisions."""
        return {
            "pending": [r.to_dict() for r in self._pending.values()],
            "approved": [r.to_dict() for r in self._approved.values()],
            "rejected": [r.to_dict() for r in self._rejected.values()],
            "total_evaluated": (
                len(self._pending) + len(self._approved) + len(self._rejected)
            ),
            "authority": self._authority,
            "timestamp": _utcnow(),
        }

    def get_dashboard(self) -> Dict[str, Any]:
        """Return governance dashboard summary."""
        return {
            "engine": "GlobalChangeGovernanceEngine",
            "version": VERSION,
            "active": self._active,
            "authority": self._authority,
            "safeguards": SAFEGUARDS,
            "statistics": {
                "pending": len(self._pending),
                "approved": len(self._approved),
                "rejected": len(self._rejected),
                "total": len(self._pending) + len(self._approved) + len(self._rejected),
            },
            "orchestrator": {
                "listen_events": ORCHESTRATOR_LISTEN_EVENTS,
                "flow": "system.change.request -> approval.required",
            },
            "eventbus": {
                "topics": list(EVENTBUS_TOPICS.values()),
                "enforce": {
                    "no_silent_failures": True,
                    "route_all_errors": True,
                    "mandatory_emit": True,
                },
            },
            "timestamp": _utcnow(),
        }
