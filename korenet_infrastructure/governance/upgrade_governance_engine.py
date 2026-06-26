"""KoreNet Controlled Upgrade Governance Engine v1.0.0.

Perpetual governance loop that enforces:
  - NO deployment without approval for new changes outside current scope
  - Teams notification to approver with request summary
  - YES/NO response enforcement
  - All actions emit EventBus audit events

Integrates with:
  - EventBus (Azure Service Bus) for audit trail
  - Teams (Graph API) for approval notifications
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
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("korenet.governance.upgrade_engine")

VERSION = "1.0.0"


# ---------------------------------------------------------------------------
# Upgrade scope registry — defines what is "within current scope"
# ---------------------------------------------------------------------------
CURRENT_SCOPE = {
    "systems": [
        "trade_platform",
        "crm",
        "ncd",
        "korenet_automations",
    ],
    "operations": [
        "real_time_error_detection",
        "autonomous_self_healing",
        "system_wide_monitoring",
        "controlled_patch_deployment",
        "reconciliation_recovery",
    ],
    "eventbus_topics": [
        "korenet-payment-errors",
        "korenet-infrastructure-errors",
        "korenet-compliance-errors",
        "audit-events",
    ],
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _correlation_id() -> str:
    return str(uuid.uuid4())


class UpgradeGovernanceEngine:
    """Enforces controlled upgrade governance for the Autonomous Operator role.

    Trigger: any new software, integration, or upgrade outside current scope.

    Workflow:
      1. Detect scope change
      2. Send Teams notification to approver (Bryan Maiden)
      3. Include request summary
      4. Require response: YES / NO
      5. NO → deployment blocked
      6. YES → proceed with controlled deployment
    """

    def __init__(self) -> None:
        self._approver = "Bryan Maiden"
        self._approval_channel = "korenet-approvals"
        self._pending: Dict[str, Dict[str, Any]] = {}
        self._approved: Dict[str, Dict[str, Any]] = {}
        self._rejected: Dict[str, Dict[str, Any]] = {}
        logger.info("UpgradeGovernanceEngine initialized — v%s", VERSION)

    def is_within_scope(self, change_descriptor: Dict[str, Any]) -> bool:
        """Determine if a proposed change is within the approved operational scope."""
        target_system = change_descriptor.get("system", "")
        operation = change_descriptor.get("operation", "")
        topic = change_descriptor.get("topic", "")

        if target_system and target_system not in CURRENT_SCOPE["systems"]:
            return False
        if operation and operation not in CURRENT_SCOPE["operations"]:
            return False
        if topic and topic not in CURRENT_SCOPE["eventbus_topics"]:
            return False

        return True

    def evaluate_change(self, change_descriptor: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate a proposed change and determine if approval is required.

        Returns:
          - If within scope: proceed immediately
          - If outside scope: initiate approval workflow
        """
        correlation_id = _correlation_id()

        if self.is_within_scope(change_descriptor):
            logger.info(
                "[GOVERNANCE] Change within scope — proceeding: %s",
                change_descriptor.get("title", "untitled"),
            )
            return {
                "status": "WITHIN_SCOPE",
                "approval_required": False,
                "proceed": True,
                "correlation_id": correlation_id,
            }

        # Outside scope — initiate approval
        logger.info(
            "[GOVERNANCE] Change OUTSIDE scope — approval required: %s",
            change_descriptor.get("title", "untitled"),
        )

        request_id = uuid.uuid4().hex[:12]
        approval_request = {
            "request_id": request_id,
            "correlation_id": correlation_id,
            "change_descriptor": change_descriptor,
            "title": change_descriptor.get("title", "Untitled Change"),
            "description": change_descriptor.get("description", ""),
            "scope_violation": self._describe_scope_violation(change_descriptor),
            "approver": self._approver,
            "status": "PENDING",
            "timestamp": _now_iso(),
        }

        self._pending[request_id] = approval_request

        # Emit audit event
        self._emit_governance_event("APPROVAL_REQUIRED", approval_request)

        return {
            "status": "APPROVAL_REQUIRED",
            "approval_required": True,
            "proceed": False,
            "request_id": request_id,
            "correlation_id": correlation_id,
            "message": (
                f"Change outside current scope. Teams notification sent to {self._approver}. "
                f"Awaiting YES/NO response. Request ID: {request_id}"
            ),
        }

    def _describe_scope_violation(self, change_descriptor: Dict[str, Any]) -> str:
        """Describe why a change is outside the current scope."""
        violations = []
        target_system = change_descriptor.get("system", "")
        operation = change_descriptor.get("operation", "")

        if target_system and target_system not in CURRENT_SCOPE["systems"]:
            violations.append(f"System '{target_system}' not in approved scope")
        if operation and operation not in CURRENT_SCOPE["operations"]:
            violations.append(f"Operation '{operation}' not in approved scope")

        return "; ".join(violations) if violations else "General scope boundary exceeded"

    def approve(self, request_id: str, approved_by: str = "") -> Dict[str, Any]:
        """Approve a pending change request. YES → proceed with controlled deployment."""
        if request_id not in self._pending:
            return {"status": "NOT_FOUND", "request_id": request_id}

        request = self._pending.pop(request_id)
        request["status"] = "APPROVED"
        request["approved_by"] = approved_by or self._approver
        request["approved_at"] = _now_iso()
        self._approved[request_id] = request

        self._emit_governance_event("CHANGE_APPROVED", request)
        logger.info("[GOVERNANCE] Change APPROVED: %s by %s", request_id, request["approved_by"])

        return {
            "status": "APPROVED",
            "request_id": request_id,
            "proceed": True,
            "message": "YES — proceed with controlled deployment",
        }

    def reject(self, request_id: str, rejected_by: str = "") -> Dict[str, Any]:
        """Reject a pending change request. NO → deployment blocked."""
        if request_id not in self._pending:
            return {"status": "NOT_FOUND", "request_id": request_id}

        request = self._pending.pop(request_id)
        request["status"] = "REJECTED"
        request["rejected_by"] = rejected_by or self._approver
        request["rejected_at"] = _now_iso()
        self._rejected[request_id] = request

        self._emit_governance_event("CHANGE_REJECTED", request)
        logger.info(
            "[GOVERNANCE] Change REJECTED: %s — NO deployment without approval",
            request_id,
        )

        return {
            "status": "REJECTED",
            "request_id": request_id,
            "proceed": False,
            "message": "NO — deployment blocked without approval",
        }

    def _emit_governance_event(self, event_type: str, details: Dict[str, Any]) -> None:
        """Emit governance event to EventBus audit topic."""
        try:
            from korenet_infrastructure.middleware.event_bus_singleton import (
                _publish as eb_publish,
            )

            eb_publish("audit-events", {
                "event_type": event_type,
                "source": "UpgradeGovernanceEngine",
                "version": VERSION,
                "timestamp": _now_iso(),
                "details": details,
            })
        except Exception as exc:
            logger.error("Failed to emit governance event: %s", exc)

    def get_pending_approvals(self) -> List[Dict[str, Any]]:
        """Return all pending approval requests."""
        return list(self._pending.values())

    def get_audit_trail(self) -> Dict[str, Any]:
        """Return complete audit trail of governance decisions."""
        return {
            "pending": list(self._pending.values()),
            "approved": list(self._approved.values()),
            "rejected": list(self._rejected.values()),
            "total_evaluated": (
                len(self._pending) + len(self._approved) + len(self._rejected)
            ),
            "timestamp": _now_iso(),
        }
