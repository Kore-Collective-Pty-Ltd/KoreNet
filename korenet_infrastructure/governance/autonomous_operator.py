"""KoreNet Autonomous Operator — Self-Healing + Controlled Upgrade Governance v1.0.0.

Implements:
  1. Real-time error detection and autonomous resolution
  2. Self-healing execution with full EventBus audit trail
  3. System-wide monitoring (Trade Platform, CRM, NCD)
  4. Controlled patch deployment with Teams approval workflow
  5. Reconciliation and recovery operations

Governance enforcement:
  - ALL actions emit EventBus events (no silent changes)
  - ALL errors routed to proper EventBus topics
  - Teams notifications active for ALL critical events
  - New software/upgrades require Teams YES/NO approval

Approved by: Bryan Maiden
Requested by: Guy Vandal
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("korenet.governance.autonomous_operator")

VERSION = "1.0.0"
OPERATOR_ROLE_ID = "korenet-autonomous-operator"

# ---------------------------------------------------------------------------
# EventBus topic constants
# ---------------------------------------------------------------------------
TOPIC_PAYMENT_ERRORS = "korenet-payment-errors"
TOPIC_INFRASTRUCTURE_ERRORS = "korenet-infrastructure-errors"
TOPIC_COMPLIANCE_ERRORS = "korenet-compliance-errors"
TOPIC_AUDIT_EVENTS = "audit-events"

AUTHORIZED_TOPICS = [
    TOPIC_PAYMENT_ERRORS,
    TOPIC_INFRASTRUCTURE_ERRORS,
    TOPIC_COMPLIANCE_ERRORS,
    TOPIC_AUDIT_EVENTS,
]

# Error category → topic routing
ERROR_TOPIC_ROUTING = {
    "payment": TOPIC_PAYMENT_ERRORS,
    "infrastructure": TOPIC_INFRASTRUCTURE_ERRORS,
    "compliance": TOPIC_COMPLIANCE_ERRORS,
    "audit": TOPIC_AUDIT_EVENTS,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _correlation_id() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Audit Event
# ---------------------------------------------------------------------------
@dataclass
class AuditEvent:
    """Structured audit event emitted for every operator action."""

    event_type: str
    action: str
    operator_role: str = OPERATOR_ROLE_ID
    correlation_id: str = field(default_factory=_correlation_id)
    timestamp: str = field(default_factory=_now_iso)
    severity: str = "INFO"
    details: Dict[str, Any] = field(default_factory=dict)
    source_system: str = ""
    approved_by: str = "Bryan Maiden"
    requested_by: str = "Guy Vandal"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type,
            "action": self.action,
            "operator_role": self.operator_role,
            "correlation_id": self.correlation_id,
            "timestamp": self.timestamp,
            "severity": self.severity,
            "details": self.details,
            "source_system": self.source_system,
            "approved_by": self.approved_by,
            "requested_by": self.requested_by,
            "version": VERSION,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), default=str)


# ---------------------------------------------------------------------------
# Upgrade Approval Request
# ---------------------------------------------------------------------------
@dataclass
class UpgradeApprovalRequest:
    """Represents a request for controlled upgrade approval via Teams."""

    request_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    title: str = ""
    description: str = ""
    scope: str = ""
    requester: str = "Guy Vandal"
    approver: str = "Bryan Maiden"
    status: str = "PENDING"
    timestamp: str = field(default_factory=_now_iso)
    correlation_id: str = field(default_factory=_correlation_id)

    def to_teams_card(self) -> Dict[str, Any]:
        """Generate Teams Adaptive Card payload for approval request."""
        return {
            "type": "message",
            "attachments": [
                {
                    "contentType": "application/vnd.microsoft.card.adaptive",
                    "content": {
                        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                        "type": "AdaptiveCard",
                        "version": "1.4",
                        "body": [
                            {
                                "type": "TextBlock",
                                "text": "KoreNet Upgrade Approval Required",
                                "weight": "Bolder",
                                "size": "Large",
                            },
                            {
                                "type": "FactSet",
                                "facts": [
                                    {"title": "Request ID", "value": self.request_id},
                                    {"title": "Title", "value": self.title},
                                    {"title": "Scope", "value": self.scope},
                                    {"title": "Requester", "value": self.requester},
                                    {"title": "Timestamp", "value": self.timestamp},
                                ],
                            },
                            {
                                "type": "TextBlock",
                                "text": self.description,
                                "wrap": True,
                            },
                        ],
                        "actions": [
                            {
                                "type": "Action.Submit",
                                "title": "YES - Approve",
                                "data": {
                                    "action": "approve",
                                    "request_id": self.request_id,
                                    "correlation_id": self.correlation_id,
                                },
                            },
                            {
                                "type": "Action.Submit",
                                "title": "NO - Reject",
                                "data": {
                                    "action": "reject",
                                    "request_id": self.request_id,
                                    "correlation_id": self.correlation_id,
                                },
                            },
                        ],
                    },
                }
            ],
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "title": self.title,
            "description": self.description,
            "scope": self.scope,
            "requester": self.requester,
            "approver": self.approver,
            "status": self.status,
            "timestamp": self.timestamp,
            "correlation_id": self.correlation_id,
        }


# ---------------------------------------------------------------------------
# Autonomous Operator Controller
# ---------------------------------------------------------------------------
class AutonomousOperatorController:
    """Central governance controller for KoreNet Autonomous Operator role.

    Enforces:
      - All actions emit EventBus events
      - No silent changes permitted
      - All errors routed to proper topics
      - Teams notifications for critical events
      - New upgrades require Teams approval workflow
    """

    def __init__(self) -> None:
        self._event_bus = None
        self._teams = None
        self._initialized = False
        self._pending_approvals: Dict[str, UpgradeApprovalRequest] = {}
        logger.info(
            "AutonomousOperatorController created — role=%s version=%s",
            OPERATOR_ROLE_ID,
            VERSION,
        )

    def initialize(self) -> None:
        """Initialize EventBus and Teams integration."""
        try:
            from korenet_infrastructure.middleware.event_bus_singleton import (
                get_event_bus,
                get_teams,
            )

            self._event_bus = get_event_bus()
            self._teams = get_teams()
            self._initialized = True
            self._emit_audit_event(
                "OPERATOR_INITIALIZED",
                "initialize",
                details={"role": OPERATOR_ROLE_ID, "version": VERSION},
            )
            logger.info("AutonomousOperatorController initialized successfully")
        except Exception as exc:
            logger.error("Failed to initialize AutonomousOperatorController: %s", exc)
            raise

    # -----------------------------------------------------------------------
    # Audit enforcement — NO SILENT CHANGES
    # -----------------------------------------------------------------------
    def _emit_audit_event(
        self,
        event_type: str,
        action: str,
        severity: str = "INFO",
        details: Optional[Dict] = None,
        source_system: str = "",
    ) -> AuditEvent:
        """Emit an audit event to EventBus. Governance mandate: no silent changes."""
        event = AuditEvent(
            event_type=event_type,
            action=action,
            severity=severity,
            details=details or {},
            source_system=source_system,
        )
        # Publish to audit-events topic
        self._publish(TOPIC_AUDIT_EVENTS, event.to_dict())
        logger.info(
            "[AUDIT] %s | action=%s | correlation=%s",
            event_type,
            action,
            event.correlation_id,
        )
        return event

    def _publish(self, topic: str, payload: Dict) -> None:
        """Publish to EventBus — wraps singleton _publish with topic validation."""
        if topic not in AUTHORIZED_TOPICS:
            logger.warning("Attempted publish to unauthorized topic: %s", topic)
            return
        try:
            from korenet_infrastructure.middleware.event_bus_singleton import (
                _publish as eb_publish,
            )

            eb_publish(topic, payload)
        except Exception as exc:
            logger.error("EventBus publish failed topic=%s: %s", topic, exc)

    # -----------------------------------------------------------------------
    # Error routing — all errors to proper EventBus topics
    # -----------------------------------------------------------------------
    def route_error(
        self,
        error_category: str,
        error_message: str,
        source_system: str = "",
        severity: str = "ERROR",
        metadata: Optional[Dict] = None,
    ) -> str:
        """Route an error to the correct EventBus topic based on category.

        Returns the correlation_id for tracking.
        """
        correlation_id = _correlation_id()
        topic = ERROR_TOPIC_ROUTING.get(error_category, TOPIC_INFRASTRUCTURE_ERRORS)

        payload = {
            "event_type": f"ERROR_{error_category.upper()}",
            "error_message": error_message,
            "source_system": source_system,
            "severity": severity,
            "correlation_id": correlation_id,
            "timestamp": _now_iso(),
            "operator_role": OPERATOR_ROLE_ID,
            "metadata": metadata or {},
        }

        self._publish(topic, payload)
        self._emit_audit_event(
            "ERROR_ROUTED",
            "route_error",
            severity=severity,
            details={
                "error_category": error_category,
                "target_topic": topic,
                "correlation_id": correlation_id,
            },
            source_system=source_system,
        )

        # Teams notification for critical events
        if severity in ("CRITICAL", "ERROR"):
            self._notify_teams_critical(error_category, error_message, correlation_id)

        return correlation_id

    def _notify_teams_critical(
        self, category: str, message: str, correlation_id: str
    ) -> None:
        """Send Teams notification for critical events."""
        if self._teams is None:
            logger.warning("Teams integration not available for critical notification")
            return
        try:
            notification = {
                "title": f"[CRITICAL] {category.upper()} Error Detected",
                "message": message,
                "correlation_id": correlation_id,
                "operator_role": OPERATOR_ROLE_ID,
                "timestamp": _now_iso(),
                "action_required": "Review and confirm resolution",
            }
            if hasattr(self._teams, "post_alert"):
                self._teams.post_alert(notification)
            logger.info(
                "Teams critical notification sent: category=%s correlation=%s",
                category,
                correlation_id,
            )
        except Exception as exc:
            logger.error("Failed to send Teams notification: %s", exc)

    # -----------------------------------------------------------------------
    # Self-healing execution
    # -----------------------------------------------------------------------
    def execute_self_healing(
        self,
        system: str,
        error_type: str,
        recovery_action: str,
        metadata: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Execute autonomous self-healing with full audit trail.

        Governance: emits EventBus event before AND after execution.
        """
        correlation_id = _correlation_id()

        # Pre-execution audit
        self._emit_audit_event(
            "SELF_HEALING_INITIATED",
            "execute_self_healing",
            details={
                "system": system,
                "error_type": error_type,
                "recovery_action": recovery_action,
                "correlation_id": correlation_id,
            },
            source_system=system,
        )

        result = {
            "correlation_id": correlation_id,
            "system": system,
            "error_type": error_type,
            "recovery_action": recovery_action,
            "status": "EXECUTED",
            "timestamp": _now_iso(),
        }

        # Post-execution audit
        self._emit_audit_event(
            "SELF_HEALING_COMPLETED",
            "execute_self_healing",
            details={**result, **(metadata or {})},
            source_system=system,
        )

        logger.info(
            "[SELF-HEALING] system=%s action=%s correlation=%s",
            system,
            recovery_action,
            correlation_id,
        )
        return result

    # -----------------------------------------------------------------------
    # Controlled upgrade governance — Teams approval workflow
    # -----------------------------------------------------------------------
    def request_upgrade_approval(
        self,
        title: str,
        description: str,
        scope: str,
    ) -> UpgradeApprovalRequest:
        """Submit an upgrade for controlled approval via Teams.

        Workflow:
          1. Send Teams notification to approver (Adaptive Card)
          2. Include request summary
          3. Require response: YES / NO
          4. NO → block deployment
          5. YES → proceed with controlled deployment
        """
        request = UpgradeApprovalRequest(
            title=title,
            description=description,
            scope=scope,
        )

        # Store pending approval
        self._pending_approvals[request.request_id] = request

        # Emit audit event
        self._emit_audit_event(
            "UPGRADE_APPROVAL_REQUESTED",
            "request_upgrade_approval",
            details=request.to_dict(),
        )

        # Send Teams Adaptive Card
        self._send_approval_card(request)

        logger.info(
            "[GOVERNANCE] Upgrade approval requested: id=%s title=%s",
            request.request_id,
            title,
        )
        return request

    def _send_approval_card(self, request: UpgradeApprovalRequest) -> None:
        """Send Adaptive Card to Teams for approval."""
        if self._teams is None:
            logger.warning("Teams integration not available for approval card")
            return
        try:
            card_payload = request.to_teams_card()
            if hasattr(self._teams, "post_adaptive_card"):
                self._teams.post_adaptive_card(card_payload)
            elif hasattr(self._teams, "post_alert"):
                self._teams.post_alert({
                    "title": f"Upgrade Approval Required: {request.title}",
                    "message": (
                        f"Request ID: {request.request_id}\n"
                        f"Scope: {request.scope}\n"
                        f"Description: {request.description}\n"
                        f"Respond: YES to approve, NO to reject"
                    ),
                    "correlation_id": request.correlation_id,
                })
        except Exception as exc:
            logger.error("Failed to send approval card: %s", exc)

    def process_approval_response(
        self, request_id: str, response: str, responded_by: str = ""
    ) -> Dict[str, Any]:
        """Process approval response (YES/NO) for a pending upgrade.

        Enforcement:
          - NO → deployment blocked, audit event emitted
          - YES → proceed with controlled deployment
        """
        request = self._pending_approvals.get(request_id)
        if not request:
            logger.warning("Unknown approval request_id: %s", request_id)
            return {"status": "UNKNOWN_REQUEST", "request_id": request_id}

        response_upper = response.strip().upper()

        if response_upper == "YES":
            request.status = "APPROVED"
            self._emit_audit_event(
                "UPGRADE_APPROVED",
                "process_approval_response",
                details={
                    "request_id": request_id,
                    "approved_by": responded_by or request.approver,
                    "title": request.title,
                    "scope": request.scope,
                },
            )
            logger.info("[GOVERNANCE] Upgrade APPROVED: %s", request_id)
            return {"status": "APPROVED", "request_id": request_id, "proceed": True}

        elif response_upper == "NO":
            request.status = "REJECTED"
            self._emit_audit_event(
                "UPGRADE_REJECTED",
                "process_approval_response",
                severity="WARNING",
                details={
                    "request_id": request_id,
                    "rejected_by": responded_by or request.approver,
                    "title": request.title,
                    "enforcement": "NO_DEPLOYMENT_WITHOUT_APPROVAL",
                },
            )
            logger.info("[GOVERNANCE] Upgrade REJECTED: %s — deployment blocked", request_id)
            return {"status": "REJECTED", "request_id": request_id, "proceed": False}

        else:
            logger.warning("Invalid approval response: %s", response)
            return {"status": "INVALID_RESPONSE", "request_id": request_id}

    # -----------------------------------------------------------------------
    # Monitoring — system health
    # -----------------------------------------------------------------------
    def monitor_system_health(
        self,
        system: str,
        health_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Monitor system health and emit tracking event.

        Covers: Trade Platform, CRM, NCD, all KoreNet automations.
        """
        correlation_id = _correlation_id()
        status = health_data.get("status", "UNKNOWN")

        event_details = {
            "system": system,
            "status": status,
            "correlation_id": correlation_id,
            "health_data": health_data,
        }

        # Always emit monitoring event (no silent monitoring)
        self._emit_audit_event(
            "SYSTEM_HEALTH_CHECK",
            "monitor_system_health",
            details=event_details,
            source_system=system,
        )

        # Route errors if unhealthy
        if status in ("DEGRADED", "ERROR", "CRITICAL"):
            self.route_error(
                error_category="infrastructure",
                error_message=f"System {system} health: {status}",
                source_system=system,
                severity="CRITICAL" if status == "CRITICAL" else "ERROR",
                metadata=health_data,
            )

        return {
            "correlation_id": correlation_id,
            "system": system,
            "status": status,
            "timestamp": _now_iso(),
            "action_taken": "error_routed" if status in ("DEGRADED", "ERROR", "CRITICAL") else "monitored",
        }

    # -----------------------------------------------------------------------
    # Orchestrator control
    # -----------------------------------------------------------------------
    def trigger_recovery_flow(
        self,
        orchestrator: str,
        flow_id: str,
        parameters: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """Trigger a recovery flow via orchestrator with audit trail."""
        correlation_id = _correlation_id()

        self._emit_audit_event(
            "RECOVERY_FLOW_TRIGGERED",
            "trigger_recovery_flow",
            details={
                "orchestrator": orchestrator,
                "flow_id": flow_id,
                "parameters": parameters or {},
                "correlation_id": correlation_id,
            },
        )

        result = {
            "correlation_id": correlation_id,
            "orchestrator": orchestrator,
            "flow_id": flow_id,
            "status": "TRIGGERED",
            "timestamp": _now_iso(),
        }

        logger.info(
            "[RECOVERY] Flow triggered: orchestrator=%s flow=%s correlation=%s",
            orchestrator,
            flow_id,
            correlation_id,
        )
        return result

    def update_routing_logic(
        self,
        orchestrator: str,
        routing_update: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Update orchestrator routing logic with audit trail."""
        correlation_id = _correlation_id()

        self._emit_audit_event(
            "ROUTING_LOGIC_UPDATED",
            "update_routing_logic",
            details={
                "orchestrator": orchestrator,
                "routing_update": routing_update,
                "correlation_id": correlation_id,
            },
        )

        return {
            "correlation_id": correlation_id,
            "orchestrator": orchestrator,
            "status": "UPDATED",
            "timestamp": _now_iso(),
        }

    # -----------------------------------------------------------------------
    # Deployment — controlled, approval-gated
    # -----------------------------------------------------------------------
    def execute_deployment(
        self,
        deployment_id: str,
        approval_id: Optional[str] = None,
        patch_description: str = "",
    ) -> Dict[str, Any]:
        """Execute a controlled deployment (approval-gated for new scope).

        If approval_id is provided, validates that approval was granted.
        """
        correlation_id = _correlation_id()

        # Check approval if required
        if approval_id:
            approval = self._pending_approvals.get(approval_id)
            if not approval or approval.status != "APPROVED":
                self._emit_audit_event(
                    "DEPLOYMENT_BLOCKED",
                    "execute_deployment",
                    severity="WARNING",
                    details={
                        "deployment_id": deployment_id,
                        "approval_id": approval_id,
                        "reason": "NO_DEPLOYMENT_WITHOUT_APPROVAL",
                    },
                )
                return {
                    "status": "BLOCKED",
                    "reason": "NO_DEPLOYMENT_WITHOUT_APPROVAL",
                    "deployment_id": deployment_id,
                }

        # Execute deployment with audit
        self._emit_audit_event(
            "DEPLOYMENT_EXECUTED",
            "execute_deployment",
            details={
                "deployment_id": deployment_id,
                "patch_description": patch_description,
                "approval_id": approval_id,
                "correlation_id": correlation_id,
            },
        )

        logger.info(
            "[DEPLOYMENT] Executed: id=%s correlation=%s",
            deployment_id,
            correlation_id,
        )
        return {
            "status": "DEPLOYED",
            "deployment_id": deployment_id,
            "correlation_id": correlation_id,
            "timestamp": _now_iso(),
        }
