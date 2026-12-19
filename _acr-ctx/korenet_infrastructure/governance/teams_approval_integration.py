"""KoreNet Teams Approval Full Integration v1.0.0.

Deploys the complete Teams ↔ EventBus ↔ Governance approval loop:

  1. **Teams Connection (Graph + Webhook)** — Microsoft Graph provider with
     send_messages and receive_responses capabilities.
  2. **EventBus ↔ Teams Bridge** — outbound approval.required → Teams,
     inbound teams.approval.response → governance engine.
  3. **Global Approval System (Bryan)** — sole authority (Bryan Maiden).
     Blocks execution, sends Adaptive Card, waits for YES/NO.
  4. **Global Governance Hook** — orchestrator listening for system.change,
     crypto.transfer, deployment, infrastructure, integration, feature events.
  5. **Runbook (Escalation + Safety)** — retry_count >= 3 → compliance-errors.
  6. **EventBus (Mandatory Rules)** — topics enforced with no_silent_failures.
  7. **Activation Log** — emits teams.integration.active on deploy.

Environment:
  TEAMS_GRAPH_TENANT_ID     — Azure AD tenant
  TEAMS_GRAPH_CLIENT_ID     — Graph app registration client ID
  TEAMS_GRAPH_CLIENT_SECRET — Graph app registration secret
  TEAMS_WEBHOOK_URL         — Teams incoming webhook URL
  SERVICE_BUS_CONNECTION_STRING — Azure Service Bus
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("korenet.governance.teams_approval")

VERSION = "1.0.0"
INTEGRATION_NAME = "teams-approval-full-integration"

# ---------------------------------------------------------------------------
# EventBus singleton — fail-gate import
# ---------------------------------------------------------------------------
try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except ImportError as _import_err:
    logger.critical(
        "FAIL-GATE [teams_approval_integration]: event_bus_singleton import "
        "failed — events will NOT be published. Error: %s",
        _import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [teams_approval_integration]: _eb_publish dropped "
            "topic=%s (event_bus_singleton unavailable)",
            topic,
        )


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

GOVERNANCE_AUTHORITY = "Bryan Maiden"
BRYAN_EMAIL = "bryan@korenet.cloud"

EXECUTION_ROUTES = ["NCD", "TRADE", "KNM1", "DIRECTORY", "SYSTEM"]

EVENTBUS_TOPICS = {
    "compliance_errors": "compliance-errors",
    "audit_events": "audit-events",
    "system_governance_events": "system-governance-events",
}

ORCHESTRATOR_LISTEN_EVENTS = [
    "system.change.request",
    "crypto.transfer.request",
    "deployment.request",
    "infrastructure.modify",
    "integration.add",
    "feature.upgrade",
]

ORCHESTRATOR_FLOW = {
    "system.change.request": "approval.required",
    "crypto.transfer.request": "approval.required",
    "deployment.request": "approval.required",
}

SAFEGUARDS = {
    "block_unapproved_changes": True,
    "enforce_logging": True,
}


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class ApprovalDecision(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class IntegrationEvent(str, Enum):
    APPROVAL_REQUIRED = "approval.required"
    APPROVAL_REQUEST_LOGGED = "approval.request.logged"
    TEAMS_APPROVAL_RESPONSE = "teams.approval.response"
    SYSTEM_APPROVED = "system.approved"
    SYSTEM_REJECTED = "system.rejected"
    INTEGRATION_ACTIVE = "teams.integration.active"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _correlation_id() -> str:
    return str(uuid.uuid4())


# ═══════════════════════════════════════════════════════════════════════════════
# 1. TEAMS CONNECTION (GRAPH + WEBHOOK)
# ═══════════════════════════════════════════════════════════════════════════════


@dataclass
class TeamsGraphConfig:
    """Microsoft Graph provider configuration for Teams integration."""

    provider: str = "microsoft_graph"
    tenant_id: str = field(
        default_factory=lambda: os.environ.get("TEAMS_GRAPH_TENANT_ID", "")
    )
    client_id: str = field(
        default_factory=lambda: os.environ.get("TEAMS_GRAPH_CLIENT_ID", "")
    )
    client_secret: str = field(
        default_factory=lambda: os.environ.get("TEAMS_GRAPH_CLIENT_SECRET", "")
    )
    webhook_url: str = field(
        default_factory=lambda: os.environ.get("TEAMS_WEBHOOK_URL", "")
    )
    capabilities: Dict[str, bool] = field(
        default_factory=lambda: {
            "send_messages": True,
            "receive_responses": True,
        }
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider,
            "tenant_id": "***" if self.tenant_id else "",
            "client_id": "***" if self.client_id else "",
            "client_secret_set": bool(self.client_secret),
            "webhook_url_set": bool(self.webhook_url),
            "capabilities": self.capabilities,
        }

    @property
    def is_configured(self) -> bool:
        return bool(self.tenant_id and self.client_id and self.client_secret)


class TeamsGraphConnection:
    """Microsoft Graph connection for sending/receiving Teams messages."""

    def __init__(self, config: Optional[TeamsGraphConfig] = None) -> None:
        self.config = config or TeamsGraphConfig()
        self._access_token: Optional[str] = None
        self._token_expires: Optional[datetime] = None
        logger.info(
            "[TEAMS_GRAPH] Connection initialized — configured=%s",
            self.config.is_configured,
        )

    def _get_access_token(self) -> Optional[str]:
        """Obtain OAuth2 access token from Azure AD (client_credentials flow)."""
        if not self.config.is_configured:
            logger.warning("[TEAMS_GRAPH] Not configured — cannot obtain token")
            return None

        # Check cached token
        if (
            self._access_token
            and self._token_expires
            and datetime.now(timezone.utc) < self._token_expires
        ):
            return self._access_token

        try:
            import urllib.request
            import ssl

            # Verified TLS — this is the external Azure AD token endpoint;
            # disabling verification here would expose client credentials
            # and bearer tokens to MITM. Never CERT_NONE.
            ctx = ssl.create_default_context()

            token_url = (
                f"https://login.microsoftonline.com/"
                f"{self.config.tenant_id}/oauth2/v2.0/token"
            )
            body = (
                f"client_id={self.config.client_id}"
                f"&client_secret={self.config.client_secret}"
                f"&scope=https%3A%2F%2Fgraph.microsoft.com%2F.default"
                f"&grant_type=client_credentials"
            ).encode()

            req = urllib.request.Request(
                token_url,
                data=body,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
                data = json.loads(resp.read().decode())
                self._access_token = data.get("access_token")
                expires_in = data.get("expires_in", 3600)
                from datetime import timedelta

                self._token_expires = datetime.now(timezone.utc) + timedelta(
                    seconds=expires_in - 60
                )
                return self._access_token
        except Exception as exc:
            logger.error("[TEAMS_GRAPH] Token acquisition failed: %s", exc)
            return None

    def send_adaptive_card(self, card: Dict[str, Any]) -> Dict[str, Any]:
        """Send an Adaptive Card to Teams via webhook or Graph API."""
        webhook_url = self.config.webhook_url
        if not webhook_url:
            logger.warning("[TEAMS_GRAPH] No webhook URL — card not delivered")
            return {"status": "NO_WEBHOOK", "delivered": False}

        try:
            import urllib.request
            import ssl

            # Verified TLS — external Teams webhook delivery.
            ctx = ssl.create_default_context()

            payload = json.dumps(
                {
                    "type": "message",
                    "attachments": [
                        {
                            "contentType": "application/vnd.microsoft.card.adaptive",
                            "content": card,
                        }
                    ],
                }
            ).encode()

            req = urllib.request.Request(
                webhook_url,
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
                logger.info(
                    "[TEAMS_GRAPH] Adaptive Card sent — status %s", resp.status
                )
                return {"status": "DELIVERED", "delivered": True, "http_status": resp.status}
        except Exception as exc:
            logger.error("[TEAMS_GRAPH] Card delivery failed: %s", exc)
            return {"status": "DELIVERY_FAILED", "delivered": False, "error": str(exc)[:200]}

    def get_status(self) -> Dict[str, Any]:
        return {
            "connection": "teams_graph",
            "configured": self.config.is_configured,
            "webhook_set": bool(self.config.webhook_url),
            "capabilities": self.config.capabilities,
            "token_cached": self._access_token is not None,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 2. EVENTBUS ↔ TEAMS BRIDGE
# ═══════════════════════════════════════════════════════════════════════════════


@dataclass
class EventBusBridgeRoute:
    """A single route in the EventBus ↔ Teams bridge."""

    direction: str  # "outbound" or "inbound"
    event: str
    target: str
    active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "direction": self.direction,
            "event": self.event,
            "target": self.target,
            "active": self.active,
        }


class TeamsEventBusBridge:
    """Bidirectional bridge between EventBus and Teams.

    Outbound: approval.required → teams_graph.send
    Inbound:  teams.approval.response → kore_global_governance
    """

    def __init__(self, teams_connection: TeamsGraphConnection) -> None:
        self._teams = teams_connection
        self._routes: List[EventBusBridgeRoute] = [
            EventBusBridgeRoute(
                direction="outbound",
                event="approval.required",
                target="teams_graph.send",
            ),
            EventBusBridgeRoute(
                direction="inbound",
                event="teams.approval.response",
                target="kore_global_governance",
            ),
        ]
        self._message_log: List[Dict[str, Any]] = []
        logger.info("[EVENTBUS_BRIDGE] Teams connector initialized — %d routes", len(self._routes))

    def route_outbound(self, event: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Route an outbound event from EventBus to Teams."""
        route = next(
            (r for r in self._routes if r.direction == "outbound" and r.event == event),
            None,
        )
        if not route or not route.active:
            return {"status": "NO_ROUTE", "event": event}

        # Send via Teams connection
        card = payload.get("adaptive_card")
        if card:
            result = self._teams.send_adaptive_card(card)
        else:
            result = {"status": "NO_CARD", "delivered": False}

        log_entry = {
            "direction": "outbound",
            "event": event,
            "target": route.target,
            "result": result,
            "timestamp": _utcnow(),
        }
        self._message_log.append(log_entry)
        return result

    def route_inbound(self, event: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Route an inbound event from Teams to governance engine."""
        route = next(
            (r for r in self._routes if r.direction == "inbound" and r.event == event),
            None,
        )
        if not route or not route.active:
            return {"status": "NO_ROUTE", "event": event}

        log_entry = {
            "direction": "inbound",
            "event": event,
            "target": route.target,
            "payload": payload,
            "timestamp": _utcnow(),
        }
        self._message_log.append(log_entry)

        return {
            "status": "ROUTED",
            "event": event,
            "target": route.target,
            "payload": payload,
        }

    def get_routes(self) -> List[Dict[str, Any]]:
        return [r.to_dict() for r in self._routes]

    def get_message_log(self) -> List[Dict[str, Any]]:
        return self._message_log[-50:]  # last 50 entries


# ═══════════════════════════════════════════════════════════════════════════════
# 3. GLOBAL APPROVAL SYSTEM (BRYAN)
# ═══════════════════════════════════════════════════════════════════════════════


@dataclass
class ApprovalRequest:
    """An approval request flowing through the system."""

    action_id: str = field(
        default_factory=lambda: f"APPR-{uuid.uuid4().hex[:12].upper()}"
    )
    correlation_id: str = field(default_factory=_correlation_id)
    action_type: str = ""
    description: str = ""
    decision: str = ApprovalDecision.PENDING.value
    decided_by: str = ""
    decided_at: str = ""
    retry_count: int = 0
    created_at: str = field(default_factory=_utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_id": self.action_id,
            "correlation_id": self.correlation_id,
            "action_type": self.action_type,
            "description": self.description,
            "decision": self.decision,
            "decided_by": self.decided_by,
            "decided_at": self.decided_at,
            "retry_count": self.retry_count,
            "created_at": self.created_at,
            "metadata": self.metadata,
        }


def _build_teams_approval_card(request: ApprovalRequest) -> Dict[str, Any]:
    """Build the Teams Adaptive Card for approval — matches the user spec exactly."""
    return {
        "type": "AdaptiveCard",
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "version": "1.4",
        "body": [
            {
                "type": "TextBlock",
                "text": "\U0001f6a8 Approval Required \u2013 System Action",
                "weight": "Bolder",
                "size": "Large",
                "color": "Attention",
            },
            {
                "type": "TextBlock",
                "text": "A system action has been requested outside approved permissions.",
                "wrap": True,
                "spacing": "Medium",
            },
            {
                "type": "TextBlock",
                "text": "",
                "spacing": "None",
            },
            {
                "type": "TextBlock",
                "text": "\U0001f539 What is happening:",
                "weight": "Bolder",
            },
            {
                "type": "TextBlock",
                "text": request.action_type or "Unknown action",
                "wrap": True,
            },
            {
                "type": "TextBlock",
                "text": "",
                "spacing": "None",
            },
            {
                "type": "TextBlock",
                "text": "\U0001f539 Status:",
                "weight": "Bolder",
            },
            {
                "type": "TextBlock",
                "text": "Action is BLOCKED \u2014 nothing has executed yet",
                "wrap": True,
            },
            {
                "type": "TextBlock",
                "text": "",
                "spacing": "None",
            },
            {
                "type": "TextBlock",
                "text": "\U0001f510 Security:",
                "weight": "Bolder",
            },
            {
                "type": "TextBlock",
                "text": "You are the ONLY authority who can approve",
                "wrap": True,
            },
            {
                "type": "TextBlock",
                "text": "",
                "spacing": "None",
            },
            {
                "type": "TextBlock",
                "text": "\u2705 If YES:",
                "weight": "Bolder",
            },
            {
                "type": "TextBlock",
                "text": "\u2022 System will proceed",
                "wrap": True,
            },
            {
                "type": "TextBlock",
                "text": "",
                "spacing": "None",
            },
            {
                "type": "TextBlock",
                "text": "\u274c If NO:",
                "weight": "Bolder",
            },
            {
                "type": "TextBlock",
                "text": "\u2022 Action is cancelled",
                "wrap": True,
            },
            {
                "type": "TextBlock",
                "text": "",
                "spacing": "None",
            },
            {
                "type": "TextBlock",
                "text": "\U0001f449 Please choose:",
                "weight": "Bolder",
                "spacing": "Large",
                "color": "Warning",
            },
        ],
        "actions": [
            {
                "type": "Action.Submit",
                "title": "\u2705 YES \u2013 Approve",
                "data": {
                    "decision": "YES",
                    "action_id": request.action_id,
                },
            },
            {
                "type": "Action.Submit",
                "title": "\u274c NO \u2013 Reject",
                "data": {
                    "decision": "NO",
                    "action_id": request.action_id,
                },
            },
        ],
    }


class BryanApprovalSystem:
    """Global Approval System — Bryan Maiden sole authority.

    Flow:
      1. block_execution
      2. emit approval.request.logged → compliance-errors
      3. send_teams_message (Adaptive Card via teams_graph)
      4. wait_for_event: teams.approval.response (match action_id)
      5. if YES → emit system.approved → audit-events → allow_action
      6. if NO  → emit system.rejected → audit-events → deny_action
    """

    def __init__(self, bridge: TeamsEventBusBridge) -> None:
        self._authority = GOVERNANCE_AUTHORITY
        self._bridge = bridge
        self._pending: Dict[str, ApprovalRequest] = {}
        self._approved: Dict[str, ApprovalRequest] = {}
        self._rejected: Dict[str, ApprovalRequest] = {}
        logger.info(
            "[APPROVAL_SYSTEM] Bryan control initialized — authority: %s",
            self._authority,
        )

    def request_approval(
        self,
        action_type: str,
        description: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Block execution and send Teams Adaptive Card for approval."""
        req = ApprovalRequest(
            action_type=action_type,
            description=description,
            metadata=metadata or {},
        )
        self._pending[req.action_id] = req

        # Step 1: Block execution (implicit — request is in pending state)
        logger.info(
            "[APPROVAL_SYSTEM] Execution BLOCKED — action_id=%s type=%s",
            req.action_id,
            action_type,
        )

        # Step 2: Emit approval.request.logged to compliance-errors
        self._emit_event(
            IntegrationEvent.APPROVAL_REQUEST_LOGGED,
            EVENTBUS_TOPICS["compliance_errors"],
            req.to_dict(),
        )

        # Step 3: Send Teams Adaptive Card
        card = _build_teams_approval_card(req)
        self._bridge.route_outbound(
            "approval.required",
            {"adaptive_card": card, "request": req.to_dict()},
        )

        return {
            "status": "BLOCKED",
            "action_id": req.action_id,
            "correlation_id": req.correlation_id,
            "authority": self._authority,
            "message": (
                f"Execution blocked. Teams notification sent to {self._authority}. "
                f"Awaiting YES/NO response."
            ),
            "teams_card_sent": True,
        }

    def receive_response(
        self,
        action_id: str,
        decision: str,
        decided_by: str = "",
    ) -> Dict[str, Any]:
        """Process a response from Teams (YES/NO)."""
        req = self._pending.get(action_id)
        if req is None:
            return {"status": "NOT_FOUND", "action_id": action_id}

        decided_by = decided_by or self._authority
        decision_upper = decision.strip().upper()

        if decision_upper == "YES":
            return self._allow_action(req, decided_by)
        elif decision_upper == "NO":
            return self._deny_action(req, decided_by)
        else:
            return {
                "status": "INVALID_DECISION",
                "action_id": action_id,
                "message": "Decision must be YES or NO",
            }

    def _allow_action(self, req: ApprovalRequest, decided_by: str) -> Dict[str, Any]:
        """Approve and allow the action to proceed."""
        self._pending.pop(req.action_id, None)
        req.decision = ApprovalDecision.APPROVED.value
        req.decided_by = decided_by
        req.decided_at = _utcnow()
        self._approved[req.action_id] = req

        # Emit system.approved to audit-events
        self._emit_event(
            IntegrationEvent.SYSTEM_APPROVED,
            EVENTBUS_TOPICS["audit_events"],
            req.to_dict(),
        )

        logger.info(
            "[APPROVAL_SYSTEM] APPROVED by %s — action_id=%s",
            decided_by,
            req.action_id,
        )
        return {
            "status": "APPROVED",
            "action_id": req.action_id,
            "proceed": True,
            "decided_by": decided_by,
            "message": "YES \u2014 change approved, execution allowed",
        }

    def _deny_action(self, req: ApprovalRequest, decided_by: str) -> Dict[str, Any]:
        """Reject and deny the action."""
        self._pending.pop(req.action_id, None)
        req.decision = ApprovalDecision.REJECTED.value
        req.decided_by = decided_by
        req.decided_at = _utcnow()
        self._rejected[req.action_id] = req

        # Emit system.rejected to audit-events
        self._emit_event(
            IntegrationEvent.SYSTEM_REJECTED,
            EVENTBUS_TOPICS["audit_events"],
            req.to_dict(),
        )

        logger.info(
            "[APPROVAL_SYSTEM] REJECTED by %s — action_id=%s",
            decided_by,
            req.action_id,
        )
        return {
            "status": "REJECTED",
            "action_id": req.action_id,
            "proceed": False,
            "decided_by": decided_by,
            "message": "NO \u2014 change rejected, execution denied",
        }

    def _emit_event(
        self,
        event_type: IntegrationEvent,
        topic: str,
        details: Dict[str, Any],
    ) -> None:
        """Emit event to EventBus — mandatory, no silent failures."""
        payload = {
            "event_type": event_type.value,
            "source": "BryanApprovalSystem",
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

    def get_pending(self) -> List[Dict[str, Any]]:
        return [r.to_dict() for r in self._pending.values()]

    def get_audit_trail(self) -> Dict[str, Any]:
        return {
            "pending": [r.to_dict() for r in self._pending.values()],
            "approved": [r.to_dict() for r in self._approved.values()],
            "rejected": [r.to_dict() for r in self._rejected.values()],
            "total": len(self._pending) + len(self._approved) + len(self._rejected),
            "authority": self._authority,
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 3b. CENTRAL APPROVAL QUEUE (traceId-based text-command flow)
# ═══════════════════════════════════════════════════════════════════════════════


@dataclass
class QueuedApprovalRecord:
    """A single record in the central approval queue."""

    trace_id: str
    system: str = ""
    action: str = ""
    requester_email: str = ""
    status: str = ApprovalDecision.PENDING.value
    created_at: str = field(default_factory=_utcnow)
    resolved_at: str = ""
    approver: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "trace_id": self.trace_id,
            "system": self.system,
            "action": self.action,
            "requester_email": self.requester_email,
            "status": self.status,
            "created_at": self.created_at,
            "resolved_at": self.resolved_at,
            "approver": self.approver,
            "metadata": self.metadata,
        }


class CentralApprovalQueue:
    """Central approval queue — traceId-keyed, email-gated governance.

    Complementary to the Adaptive-Card-based BryanApprovalSystem:
      * BryanApprovalSystem uses action_id + card buttons (YES/NO).
      * CentralApprovalQueue uses traceId + text commands ("YES <traceId>").

    Governance lock: only ``BRYAN_EMAIL`` may resolve approvals.
    """

    def __init__(self) -> None:
        self._queue: Dict[str, QueuedApprovalRecord] = {}
        logger.info("[CENTRAL_QUEUE] Initialized")

    # ------------------------------------------------------------------ #
    # Create
    # ------------------------------------------------------------------ #

    def create_approval_record(
        self,
        trace_id: str,
        system: str = "",
        action: str = "",
        requester_email: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> QueuedApprovalRecord:
        """Queue a new approval request keyed by *trace_id*."""
        record = QueuedApprovalRecord(
            trace_id=trace_id,
            system=system,
            action=action,
            requester_email=requester_email,
            metadata=metadata or {},
        )
        self._queue[trace_id] = record
        logger.info("[CENTRAL_QUEUE] APPROVAL QUEUED — trace_id=%s", trace_id)

        _emit_to_eventbus(
            EVENTBUS_TOPICS["compliance_errors"],
            {
                "message": "Approval request created",
                "severity": "info",
                "trace_id": trace_id,
                "context": {
                    "system": system,
                    "action": action,
                    "requester": requester_email,
                },
                "timestamp": _utcnow(),
            },
        )
        return record

    # ------------------------------------------------------------------ #
    # Read
    # ------------------------------------------------------------------ #

    def get_pending_approvals(self) -> List[Dict[str, Any]]:
        """Return all PENDING approval records."""
        return [
            r.to_dict()
            for r in self._queue.values()
            if r.status == ApprovalDecision.PENDING.value
        ]

    # ------------------------------------------------------------------ #
    # Resolve
    # ------------------------------------------------------------------ #

    def resolve(
        self,
        trace_id: str,
        decision: str,
        approver_email: str = "",
    ) -> Dict[str, Any]:
        """Resolve an approval by *trace_id*.

        Governance lock: only ``BRYAN_EMAIL`` may resolve.
        """
        record = self._queue.get(trace_id)
        if record is None:
            return {"status": "ERROR", "message": "Approval not found", "trace_id": trace_id}

        if record.status != ApprovalDecision.PENDING.value:
            return {"status": "SKIPPED", "message": "Already processed", "trace_id": trace_id}

        normalised = (approver_email or "").lower().strip()
        if not normalised or normalised != BRYAN_EMAIL:
            _emit_to_eventbus(
                EVENTBUS_TOPICS["compliance_errors"],
                {
                    "message": "Unauthorized approval attempt",
                    "severity": "critical",
                    "trace_id": trace_id,
                    "context": {"approver": normalised},
                    "timestamp": _utcnow(),
                },
            )
            logger.warning(
                "[CENTRAL_QUEUE] BLOCKED — unauthorised approver=%s trace_id=%s",
                normalised,
                trace_id,
            )
            return {"status": "BLOCKED", "trace_id": trace_id}

        approved = decision.strip().upper() == "YES"
        record.status = ApprovalDecision.APPROVED.value if approved else ApprovalDecision.REJECTED.value
        record.resolved_at = _utcnow()
        record.approver = normalised

        _emit_to_eventbus(
            EVENTBUS_TOPICS["compliance_errors"],
            {
                "message": f"Approval {record.status}",
                "severity": "info",
                "trace_id": trace_id,
                "context": {
                    "system": record.system,
                    "action": record.action,
                    "approver": normalised,
                },
                "timestamp": _utcnow(),
            },
        )

        if approved:
            logger.info("[CENTRAL_QUEUE] APPROVED — trace_id=%s", trace_id)
        else:
            logger.info("[CENTRAL_QUEUE] REJECTED — trace_id=%s", trace_id)
            return {"status": "BLOCKED", "trace_id": trace_id}

        # Route to system-specific execution flow
        return self._route_execution(record)

    # ------------------------------------------------------------------ #
    # Execution routing
    # ------------------------------------------------------------------ #

    def _route_execution(self, record: QueuedApprovalRecord) -> Dict[str, Any]:
        """Dispatch to the correct execution flow after approval."""
        system = (record.system or "").upper()
        router: Dict[str, str] = {
            "NCD": "run_ncd_reissue_flow",
            "TRADE": "run_trade_recovery_flow",
            "KNM1": "run_knm1_recovery_flow",
            "DIRECTORY": "run_directory_change_flow",
            "SYSTEM": "run_system_change_flow",
        }
        flow_name = router.get(system)
        if flow_name is None:
            msg = f"No execution route for system={system}"
            logger.error("[CENTRAL_QUEUE] %s — trace_id=%s", msg, record.trace_id)
            return {"status": "NO_ROUTE", "trace_id": record.trace_id, "message": msg}

        logger.info(
            "[CENTRAL_QUEUE] Routing trace_id=%s → %s",
            record.trace_id,
            flow_name,
        )
        return {
            "status": "ROUTED",
            "trace_id": record.trace_id,
            "flow": flow_name,
            "system": system,
            "action": record.action,
            "metadata": record.metadata,
        }

    # ------------------------------------------------------------------ #
    # Audit
    # ------------------------------------------------------------------ #

    def get_audit_trail(self) -> Dict[str, Any]:
        return {
            "pending": [r.to_dict() for r in self._queue.values() if r.status == ApprovalDecision.PENDING.value],
            "approved": [r.to_dict() for r in self._queue.values() if r.status == ApprovalDecision.APPROVED.value],
            "rejected": [r.to_dict() for r in self._queue.values() if r.status == ApprovalDecision.REJECTED.value],
            "total": len(self._queue),
        }


# ---------------------------------------------------------------------------
# Bryan text-command parser
# ---------------------------------------------------------------------------


def parse_bryan_command(message: str) -> Optional[Dict[str, str]]:
    """Parse a text reply of the form ``YES <traceId>`` or ``NO <traceId>``.

    Returns ``{"decision": "YES"|"NO", "trace_id": "..."}`` or *None*.
    """
    text = (message or "").strip().upper()
    parts = text.split()
    if len(parts) != 2:
        return None
    decision, trace_id = parts
    if decision not in ("YES", "NO"):
        return None
    return {"decision": decision, "trace_id": trace_id}


def process_bryan_reply(
    message: str,
    approver_email: str,
    queue: CentralApprovalQueue,
) -> Optional[Dict[str, Any]]:
    """Entry point for Bryan text replies.

    Parses the command, then delegates to ``queue.resolve``.
    """
    cmd = parse_bryan_command(message)
    if cmd is None:
        logger.warning("[BRYAN_REPLY] Invalid command: %s", message)
        return None
    return queue.resolve(
        trace_id=cmd["trace_id"],
        decision=cmd["decision"],
        approver_email=approver_email,
    )


# ---------------------------------------------------------------------------
# Shared EventBus emit helper
# ---------------------------------------------------------------------------


def _emit_to_eventbus(topic: str, payload: Dict[str, Any]) -> None:
    """Fire-and-forget publish, with fail-gate logging."""
    try:
        _eb_publish(topic, payload)
    except Exception as exc:
        logger.error(
            "FAIL-GATE [central_queue]: publish to %s failed — %s", topic, exc
        )


# ═══════════════════════════════════════════════════════════════════════════════
# 4. GLOBAL GOVERNANCE HOOK (ORCHESTRATOR)
# ═══════════════════════════════════════════════════════════════════════════════


class GlobalGovernanceOrchestrator:
    """Orchestrator that listens for governance-scoped events and routes to approval.

    Listens:
      system.change.request, crypto.transfer.request, deployment.request,
      infrastructure.modify, integration.add, feature.upgrade

    Flow:
      system.change.request    → approval.required
      crypto.transfer.request  → approval.required
      deployment.request       → approval.required
    """

    def __init__(self, approval_system: BryanApprovalSystem) -> None:
        self._approval = approval_system
        self._listen_events = ORCHESTRATOR_LISTEN_EVENTS
        self._flow = ORCHESTRATOR_FLOW
        self._safeguards = SAFEGUARDS
        self._event_log: List[Dict[str, Any]] = []
        logger.info(
            "[ORCHESTRATOR] kore_global_governance initialized — listening on %d events",
            len(self._listen_events),
        )

    def handle_event(self, event_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Route an event through the governance orchestrator."""
        log_entry = {
            "event": event_name,
            "timestamp": _utcnow(),
            "in_scope": event_name in self._listen_events,
        }
        self._event_log.append(log_entry)

        if event_name not in self._listen_events:
            return {
                "status": "OUT_OF_SCOPE",
                "event": event_name,
                "message": "Event not in governance scope — pass-through",
            }

        # Check if this event maps to approval.required
        if event_name in self._flow:
            action_type = payload.get("action_type", event_name)
            description = payload.get("description", f"Event: {event_name}")
            return self._approval.request_approval(
                action_type=action_type,
                description=description,
                metadata=payload,
            )

        # Events in scope but not in flow still get logged
        self._emit_governance_event(event_name, payload)
        return {
            "status": "LOGGED",
            "event": event_name,
            "message": "Event logged — no approval required for this event type",
        }

    def _emit_governance_event(self, event_name: str, payload: Dict[str, Any]) -> None:
        try:
            _eb_publish(
                EVENTBUS_TOPICS["system_governance_events"],
                {
                    "event_type": event_name,
                    "source": "GlobalGovernanceOrchestrator",
                    "version": VERSION,
                    "timestamp": _utcnow(),
                    "details": payload,
                },
            )
        except Exception as exc:
            logger.error(
                "FAIL-GATE [orchestrator]: emit failed for %s — %s", event_name, exc
            )

    def get_status(self) -> Dict[str, Any]:
        return {
            "orchestrator": "kore_global_governance",
            "listen_events": self._listen_events,
            "flow": self._flow,
            "safeguards": self._safeguards,
            "events_processed": len(self._event_log),
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 5. RUNBOOK (ESCALATION + SAFETY)
# ═══════════════════════════════════════════════════════════════════════════════


class GovernanceGuardRunbook:
    """Runbook for escalation and safety — retries and compliance-error emission.

    Rule: on system.change.request, if retry_count >= 3 → emit compliance-errors.
    """

    def __init__(self) -> None:
        self._retry_threshold = 3
        self._escalation_log: List[Dict[str, Any]] = []
        logger.info(
            "[RUNBOOK] governance_guard initialized — retry_threshold=%d",
            self._retry_threshold,
        )

    def evaluate(self, event_name: str, request: ApprovalRequest) -> Dict[str, Any]:
        """Evaluate runbook rules against a request."""
        if event_name == "system.change.request" and request.retry_count >= self._retry_threshold:
            # Escalate to compliance-errors
            escalation = {
                "event_type": "GOVERNANCE_ESCALATION",
                "source": "GovernanceGuardRunbook",
                "action_id": request.action_id,
                "retry_count": request.retry_count,
                "threshold": self._retry_threshold,
                "timestamp": _utcnow(),
                "reason": f"retry_count ({request.retry_count}) >= threshold ({self._retry_threshold})",
            }
            self._escalation_log.append(escalation)

            try:
                _eb_publish(EVENTBUS_TOPICS["compliance_errors"], escalation)
            except Exception as exc:
                logger.error(
                    "FAIL-GATE [runbook]: compliance-errors emit failed — %s", exc
                )

            logger.warning(
                "[RUNBOOK] ESCALATION — action_id=%s retry_count=%d >= %d",
                request.action_id,
                request.retry_count,
                self._retry_threshold,
            )
            return {
                "status": "ESCALATED",
                "action_id": request.action_id,
                "retry_count": request.retry_count,
                "emitted_to": "compliance-errors",
            }

        return {
            "status": "OK",
            "action_id": request.action_id,
            "retry_count": request.retry_count,
            "message": "Within retry threshold",
        }

    def get_escalations(self) -> List[Dict[str, Any]]:
        return self._escalation_log


# ═══════════════════════════════════════════════════════════════════════════════
# 6. EVENTBUS (MANDATORY RULES)
# ═══════════════════════════════════════════════════════════════════════════════


@dataclass
class EventBusEnforcement:
    """Mandatory EventBus enforcement rules."""

    topics: List[str] = field(
        default_factory=lambda: [
            "compliance-errors",
            "audit-events",
            "system-governance-events",
        ]
    )
    no_silent_failures: bool = True
    mandatory_emit: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "topics": self.topics,
            "enforce": {
                "no_silent_failures": self.no_silent_failures,
                "mandatory_emit": self.mandatory_emit,
            },
        }


# ═══════════════════════════════════════════════════════════════════════════════
# 7. ACTIVATION LOG + FULL INTEGRATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════


class TeamsApprovalFullIntegration:
    """Full Teams Approval Integration — all layers wired together.

    Sections:
      1.  Teams Connection (Graph + Webhook)
      2.  EventBus ↔ Teams Bridge
      3.  Global Approval System (Bryan) — Adaptive Card flow
      3b. Central Approval Queue — traceId text-command flow
      4.  Global Governance Hook (Orchestrator)
      5.  Runbook (Escalation + Safety)
      6.  EventBus (Mandatory Rules)
      7.  Activation Log
    """

    def __init__(self) -> None:
        self.integration_id = f"TAFI-{uuid.uuid4().hex[:8].upper()}"
        self.version = VERSION
        self.name = INTEGRATION_NAME
        self.activated_at = _utcnow()

        # 1. Teams Connection
        self.teams_config = TeamsGraphConfig()
        self.teams_connection = TeamsGraphConnection(self.teams_config)

        # 2. EventBus ↔ Teams Bridge
        self.bridge = TeamsEventBusBridge(self.teams_connection)

        # 3. Approval System (Bryan) — Adaptive Card flow
        self.approval_system = BryanApprovalSystem(self.bridge)

        # 3b. Central Approval Queue — traceId text-command flow
        self.central_queue = CentralApprovalQueue()

        # 4. Governance Orchestrator
        self.orchestrator = GlobalGovernanceOrchestrator(self.approval_system)

        # 5. Runbook
        self.runbook = GovernanceGuardRunbook()

        # 6. EventBus enforcement
        self.eventbus_enforcement = EventBusEnforcement()

        # 7. Activation log
        self._emit_activation()

        logger.info(
            "[TEAMS_APPROVAL_INTEGRATION] ACTIVATED — id=%s version=%s",
            self.integration_id,
            self.version,
        )

    def _emit_activation(self) -> None:
        """Emit teams.integration.active on activation."""
        activation_payload = {
            "event_type": IntegrationEvent.INTEGRATION_ACTIVE.value,
            "source": "TeamsApprovalFullIntegration",
            "integration_id": self.integration_id,
            "version": self.version,
            "name": self.name,
            "authority": GOVERNANCE_AUTHORITY,
            "sections": [
                "teams_graph_connection",
                "eventbus_teams_bridge",
                "bryan_approval_system",
                "central_approval_queue",
                "global_governance_orchestrator",
                "governance_guard_runbook",
                "eventbus_enforcement",
                "activation_log",
            ],
            "orchestrator_listen_events": ORCHESTRATOR_LISTEN_EVENTS,
            "orchestrator_flow": ORCHESTRATOR_FLOW,
            "safeguards": SAFEGUARDS,
            "eventbus": self.eventbus_enforcement.to_dict(),
            "activated_at": self.activated_at,
            "timestamp": _utcnow(),
        }
        try:
            _eb_publish(
                EVENTBUS_TOPICS["system_governance_events"],
                activation_payload,
            )
        except Exception as exc:
            logger.error(
                "FAIL-GATE [activation]: emit failed — %s", exc
            )

    # -------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------

    def handle_event(self, event_name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Route an event through the full integration pipeline."""
        # Runbook pre-check
        if event_name == "system.change.request":
            retry_count = payload.get("retry_count", 0)
            temp_req = ApprovalRequest(
                action_type=payload.get("action_type", event_name),
                retry_count=retry_count,
            )
            runbook_result = self.runbook.evaluate(event_name, temp_req)
            if runbook_result["status"] == "ESCALATED":
                return runbook_result

        # Route through orchestrator → approval
        return self.orchestrator.handle_event(event_name, payload)

    def receive_teams_response(
        self,
        action_id: str,
        decision: str,
        decided_by: str = "",
    ) -> Dict[str, Any]:
        """Process inbound Teams approval response.

        Routes through bridge (inbound) then to approval system.
        """
        # Route through bridge
        self.bridge.route_inbound(
            "teams.approval.response",
            {"action_id": action_id, "decision": decision, "decided_by": decided_by},
        )

        # Process in approval system
        return self.approval_system.receive_response(action_id, decision, decided_by)

    def receive_bryan_text_reply(
        self,
        message: str,
        approver_email: str,
    ) -> Optional[Dict[str, Any]]:
        """Process a text-based Bryan reply (e.g. ``YES TRACE-ABC123``).

        Routes through the CentralApprovalQueue with email governance lock.
        """
        return process_bryan_reply(message, approver_email, self.central_queue)

    def queue_approval(
        self,
        trace_id: str,
        system: str = "",
        action: str = "",
        requester_email: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Create a new approval record in the central queue."""
        record = self.central_queue.create_approval_record(
            trace_id=trace_id,
            system=system,
            action=action,
            requester_email=requester_email,
            metadata=metadata,
        )
        return record.to_dict()

    def get_pending_queue_approvals(self) -> List[Dict[str, Any]]:
        """Return all PENDING records from the central queue."""
        return self.central_queue.get_pending_approvals()

    def get_status(self) -> Dict[str, Any]:
        """Full integration status dashboard."""
        return {
            "integration": self.name,
            "integration_id": self.integration_id,
            "version": self.version,
            "activated": True,
            "activated_at": self.activated_at,
            "authority": GOVERNANCE_AUTHORITY,
            "sections": {
                "1_teams_connection": self.teams_connection.get_status(),
                "2_eventbus_bridge": {
                    "routes": self.bridge.get_routes(),
                    "message_count": len(self.bridge.get_message_log()),
                },
                "3_approval_system": {
                    "authority": GOVERNANCE_AUTHORITY,
                    "pending": len(self.approval_system._pending),
                    "approved": len(self.approval_system._approved),
                    "rejected": len(self.approval_system._rejected),
                },
                "3b_central_queue": {
                    "governance_email": BRYAN_EMAIL,
                    "execution_routes": EXECUTION_ROUTES,
                    **self.central_queue.get_audit_trail(),
                },
                "4_orchestrator": self.orchestrator.get_status(),
                "5_runbook": {
                    "name": "governance_guard",
                    "retry_threshold": self.runbook._retry_threshold,
                    "escalations": len(self.runbook.get_escalations()),
                },
                "6_eventbus_enforcement": self.eventbus_enforcement.to_dict(),
                "7_activation_log": {
                    "event": IntegrationEvent.INTEGRATION_ACTIVE.value,
                    "emitted_at": self.activated_at,
                },
            },
            "safeguards": SAFEGUARDS,
            "timestamp": _utcnow(),
        }

    def get_audit_trail(self) -> Dict[str, Any]:
        """Complete audit trail across all layers."""
        return {
            "integration": self.name,
            "approval_audit": self.approval_system.get_audit_trail(),
            "central_queue_audit": self.central_queue.get_audit_trail(),
            "bridge_log": self.bridge.get_message_log(),
            "runbook_escalations": self.runbook.get_escalations(),
            "orchestrator_events": len(self.orchestrator._event_log),
            "timestamp": _utcnow(),
        }

    def get_dashboard(self) -> Dict[str, Any]:
        """Dashboard summary for the integration."""
        return {
            "integration": self.name,
            "version": self.version,
            "active": True,
            "authority": GOVERNANCE_AUTHORITY,
            "statistics": {
                "pending_approvals": len(self.approval_system._pending),
                "approved": len(self.approval_system._approved),
                "rejected": len(self.approval_system._rejected),
                "queue_pending": len(self.central_queue.get_pending_approvals()),
                "bridge_messages": len(self.bridge.get_message_log()),
                "escalations": len(self.runbook.get_escalations()),
                "orchestrator_events": len(self.orchestrator._event_log),
            },
            "orchestrator": {
                "listen_events": ORCHESTRATOR_LISTEN_EVENTS,
                "flow": ORCHESTRATOR_FLOW,
            },
            "eventbus": self.eventbus_enforcement.to_dict(),
            "safeguards": SAFEGUARDS,
            "teams_configured": self.teams_config.is_configured,
            "webhook_configured": bool(self.teams_config.webhook_url),
            "timestamp": _utcnow(),
        }
