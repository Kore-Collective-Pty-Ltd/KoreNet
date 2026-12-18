# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""KoreNet Autonomous Operator — v7.7.7.

Continuous monitoring, maintenance, and stabilization service for Trade Platform,
CRM, NCD, and all connected automations. All actions logged via EventBus.
Teams notifications for errors. New software/integrations require explicit
YES/NO approval from Bryan via Teams before deployment.

Access scope:
    - Runbook execution (create / modify / trigger)
    - Orchestrator control (routing and recovery logic)
    - EventBus access (send, receive, topic routing)
    - Patch deployment capability (korenet deploy)
    - Full visibility into error channels and system health
    - Self-healing workflow execution

Governance:
    - No silent changes — all actions logged via EventBus
    - All errors routed to proper channels
    - Teams notifications remain active
    - New software/integrations require YES/NO approval via Teams
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from korenet_infrastructure.services.fleet_health_probe import _probe_url

logger = logging.getLogger("KoreNet.AutonomousOperator")

VERSION = "7.7.8"
LICK_HMAC_KEY = os.getenv("UNIVERSAL_LICK_HMAC_KEY") or os.getenv("LICK__HmacKey", "")


class OperatorAction(str, Enum):
    """Actions the autonomous operator can perform."""

    HEALTH_CHECK = "HEALTH_CHECK"
    ERROR_DETECT = "ERROR_DETECT"
    SELF_HEAL = "SELF_HEAL"
    RUNBOOK_TRIGGER = "RUNBOOK_TRIGGER"
    RUNBOOK_CREATE = "RUNBOOK_CREATE"
    RUNBOOK_MODIFY = "RUNBOOK_MODIFY"
    ORCHESTRATOR_RETRY = "ORCHESTRATOR_RETRY"
    ORCHESTRATOR_CANCEL = "ORCHESTRATOR_CANCEL"
    ORCHESTRATOR_ROUTE = "ORCHESTRATOR_ROUTE"
    PATCH_DEPLOY = "PATCH_DEPLOY"
    EVENTBUS_PUBLISH = "EVENTBUS_PUBLISH"
    EVENTBUS_CONSUME = "EVENTBUS_CONSUME"
    APPROVAL_REQUEST = "APPROVAL_REQUEST"
    APPROVAL_RECEIVED = "APPROVAL_RECEIVED"
    ESCALATION = "ESCALATION"
    SYSTEM_STABILIZE = "SYSTEM_STABILIZE"


class OperatorStatus(str, Enum):
    """Status of operator actions."""

    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ESCALATED = "ESCALATED"


class SystemDomain(str, Enum):
    """System domains under operator control."""

    TRADE_PLATFORM = "TRADE_PLATFORM"
    CRM = "CRM"
    NCD = "NCD"
    SETTLEMENT = "SETTLEMENT"
    EVENTBUS = "EVENTBUS"
    ORCHESTRATOR = "ORCHESTRATOR"
    VAULT = "VAULT"
    COMPLIANCE = "COMPLIANCE"
    INFRASTRUCTURE = "INFRASTRUCTURE"


# -- Error routing table (mirrors AGENTS.md) --
ERROR_ROUTING_TABLE: Dict[str, str] = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "infra": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
    "auth": "korenet-vault-errors",
    "operator": "korenet-operator-events",
}

# -- Monitored error topics --
MONITORED_ERROR_TOPICS: List[str] = [
    "korenet-payment-errors",
    "korenet-settlement-errors",
    "korenet-compliance-errors",
    "korenet-infrastructure-errors",
    "korenet-vault-errors",
    "korenet-operator-events",
]

_REPO_ROOT = Path(__file__).resolve().parents[2]
_ACCESS_CONFIG_PATH = _REPO_ROOT / "config" / "runbooks" / "rb-autonomous-operator-access-v1.yaml"


def _load_operator_config(config_path: Path = _ACCESS_CONFIG_PATH) -> Dict[str, Any]:
    if not config_path.is_file():
        raise RuntimeError(f"autonomous operator config missing: {config_path}")
    with config_path.open(encoding="utf-8") as stream:
        config = yaml.safe_load(stream) or {}
    if not isinstance(config, dict):
        raise RuntimeError("autonomous operator config must be an object")
    return config


def _load_health_endpoints(config_path: Path = _ACCESS_CONFIG_PATH) -> Dict[str, str]:
    """Load monitored endpoints from the governed operator access definition."""
    config = _load_operator_config(config_path)
    endpoints: Dict[str, str] = {}
    for item in config.get("monitoredSystems") or []:
        domain = str(item.get("domain") or "").strip().lower()
        endpoint = str(item.get("healthEndpoint") or "").strip()
        if not domain or not endpoint.startswith(("https://", "http://")):
            raise RuntimeError("invalid monitoredSystems entry in autonomous operator config")
        endpoints[domain] = endpoint
    if not endpoints:
        raise RuntimeError("autonomous operator config has no monitored systems")
    return endpoints


def _compute_lick_signature(data: str) -> str:
    """Compute HMAC-SHA256 LICK signature for audit anchoring."""
    if not LICK_HMAC_KEY:
        raise RuntimeError("UNIVERSAL_LICK_HMAC_KEY is required for autonomy audit signing")
    key = LICK_HMAC_KEY.encode("utf-8")
    return hmac.new(key, data.encode("utf-8"), hashlib.sha256).hexdigest()


@dataclass
class OperatorAuditEntry:
    """Immutable audit log entry for every operator action."""

    audit_id: str = field(default_factory=lambda: f"AOP-{uuid.uuid4().hex[:12]}")
    correlation_id: str = ""
    action: str = ""
    domain: str = ""
    status: str = "PENDING"
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    lick_signature: str = ""

    def __post_init__(self) -> None:
        if not self.lick_signature:
            sig_data = f"{self.audit_id}|{self.action}|{self.timestamp}"
            self.lick_signature = _compute_lick_signature(sig_data)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "audit_id": self.audit_id,
            "correlation_id": self.correlation_id,
            "action": self.action,
            "domain": self.domain,
            "status": self.status,
            "details": self.details,
            "timestamp": self.timestamp,
            "lick_signature": self.lick_signature,
        }


@dataclass
class HealthProbeResult:
    """Result of a system health probe."""

    system: str
    healthy: bool
    latency_ms: float = 0.0
    error: Optional[str] = None
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "system": self.system,
            "healthy": self.healthy,
            "latency_ms": self.latency_ms,
            "error": self.error,
            "timestamp": self.timestamp,
        }


@dataclass
class SelfHealingAction:
    """A self-healing action definition."""

    action_id: str = field(default_factory=lambda: f"SH-{uuid.uuid4().hex[:10]}")
    error_pattern: str = ""
    domain: str = ""
    runbook_id: str = ""
    description: str = ""
    max_retries: int = 3
    backoff_seconds: float = 5.0
    escalate_on_failure: bool = True
    enabled: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action_id": self.action_id,
            "error_pattern": self.error_pattern,
            "domain": self.domain,
            "runbook_id": self.runbook_id,
            "description": self.description,
            "max_retries": self.max_retries,
            "backoff_seconds": self.backoff_seconds,
            "escalate_on_failure": self.escalate_on_failure,
            "enabled": self.enabled,
        }


@dataclass
class ApprovalRequest:
    """Approval request for new software or integrations."""

    request_id: str = field(default_factory=lambda: f"APR-{uuid.uuid4().hex[:10]}")
    title: str = ""
    description: str = ""
    category: str = ""
    status: str = "AWAITING_APPROVAL"
    requested_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    resolved_at: Optional[str] = None
    approved_by: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "title": self.title,
            "description": self.description,
            "category": self.category,
            "status": self.status,
            "requested_at": self.requested_at,
            "resolved_at": self.resolved_at,
            "approved_by": self.approved_by,
        }


class AutonomousOperator:
    """KoreNet Autonomous Operator — continuous platform operations agent.

    Provides:
    - Real-time error detection via EventBus topic monitoring
    - Automated self-healing with runbook-backed recovery
    - System health probing across all domains
    - Governance-controlled patch deployment
    - Approval workflow for new software/integrations
    - Full audit trail via LICK-signed EventBus events
    - Teams notification for all operational events
    """

    def __init__(
        self,
        *,
        health_endpoints: Optional[Dict[str, str]] = None,
        health_probe: Any = _probe_url,
    ) -> None:
        self._audit_log: List[OperatorAuditEntry] = []
        self._health_history: List[HealthProbeResult] = []
        self._self_healing_actions: Dict[str, SelfHealingAction] = {}
        self._approval_requests: Dict[str, ApprovalRequest] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
        self._operation_count = 0
        self._errors_detected = 0
        self._errors_resolved = 0
        self._teams_notifications_sent = 0
        self._eventbus_publisher = None
        self._operator_config = _load_operator_config()
        self._health_endpoints = health_endpoints or _load_health_endpoints()
        self._health_probe = health_probe

        self._register_default_self_healing_actions()
        logger.info(
            "Autonomous Operator initialized — v%s — %d self-healing actions registered",
            VERSION,
            len(self._self_healing_actions),
        )

    def _register_default_self_healing_actions(self) -> None:
        """Register governed recovery proposals from the operator access config."""
        configured = self._operator_config.get("selfHealingActions") or []
        if not configured:
            raise RuntimeError("autonomous operator has no configured self-healing actions")
        for item in configured:
            action = SelfHealingAction(
                error_pattern=str(item.get("errorPattern") or ""),
                domain=str(item.get("domain") or SystemDomain.INFRASTRUCTURE.value),
                runbook_id=str(item.get("runbookId") or ""),
                description=str(item.get("description") or "Governed recovery proposal"),
                max_retries=int(item.get("maxRetries") or 1),
                backoff_seconds=float(item.get("backoffSeconds") or 5.0),
            )
            if not action.error_pattern or not action.runbook_id:
                raise RuntimeError("invalid selfHealingActions entry in operator config")
            self._self_healing_actions[action.action_id] = action

    def _record_audit(
        self,
        action: str,
        domain: str,
        status: str,
        details: Dict[str, Any],
        correlation_id: str = "",
    ) -> OperatorAuditEntry:
        """Record an audit entry and publish to EventBus."""
        if not correlation_id:
            correlation_id = uuid.uuid4().hex
        entry = OperatorAuditEntry(
            correlation_id=correlation_id,
            action=action,
            domain=domain,
            status=status,
            details=details,
        )
        self._audit_log.append(entry)
        self._operation_count += 1

        self._publish_to_eventbus("korenet-operator-events", entry.to_dict())
        return entry

    def _publish_to_eventbus(self, topic: str, payload: Dict[str, Any]) -> None:
        """Publish an event, failing closed when the governed sink is unavailable."""
        try:
            from korenet_infrastructure.middleware.event_bus_singleton import (
                _publish as _eb_publish,
            )

            _eb_publish(topic, {**payload, "source": "autonomous-operator", "version": VERSION})
        except ImportError as exc:
            logger.error("EventBus connector unavailable: topic=%s", topic)
            raise RuntimeError("EventBus connector unavailable") from exc
        except Exception as exc:
            logger.error("EventBus publish failed: topic=%s error=%s", topic, exc)
            raise RuntimeError(f"EventBus publish failed for {topic}") from exc

    def _notify_teams(self, subject: str, body: str, severity: str = "INFO") -> None:
        """Send Teams notification for operational events."""
        self._publish_to_eventbus(
            "teams-events",
            {
                "event_type": "OPERATOR_NOTIFICATION",
                "subject": subject,
                "body": body,
                "severity": severity,
                "notification_count": self._teams_notifications_sent + 1,
            },
        )
        self._teams_notifications_sent += 1
        logger.info("Teams notification: [%s] %s", severity, subject)

    # -- Health Monitoring ------------------------------------------------

    def probe_system_health(self, system: str) -> HealthProbeResult:
        """Probe health of a specific system domain."""
        endpoint = self._health_endpoints.get(system.lower())
        if not endpoint:
            result = HealthProbeResult(
                system=system,
                healthy=False,
                error=f"Unknown system: {system}",
            )
            self._health_history.append(result)
            return result

        evidence = self._health_probe(endpoint)
        result = HealthProbeResult(
            system=system,
            healthy=bool(evidence.get("healthy")),
            latency_ms=float(evidence.get("latencyMs") or 0),
            error=evidence.get("error"),
        )
        self._health_history.append(result)

        self._record_audit(
            action=OperatorAction.HEALTH_CHECK.value,
            domain=system,
            status=OperatorStatus.COMPLETED.value,
            details=result.to_dict(),
        )
        return result

    def probe_all_systems(self) -> Dict[str, Any]:
        """Probe health of all monitored systems."""
        results: List[Dict[str, Any]] = []
        unhealthy: List[str] = []

        for system in self._health_endpoints:
            probe = self.probe_system_health(system)
            results.append(probe.to_dict())
            if not probe.healthy:
                unhealthy.append(system)

        summary = {
            "total_systems": len(results),
            "healthy_count": len(results) - len(unhealthy),
            "unhealthy_count": len(unhealthy),
            "unhealthy_systems": unhealthy,
            "results": results,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        if unhealthy:
            self._notify_teams(
                subject=f"System Health Alert: {len(unhealthy)} unhealthy system(s)",
                body=f"Unhealthy systems: {', '.join(unhealthy)}",
                severity="WARNING",
            )

        return summary

    # -- Error Detection --------------------------------------------------

    def detect_error(
        self,
        error_type: str,
        domain: str,
        details: Dict[str, Any],
        correlation_id: str = "",
    ) -> Dict[str, Any]:
        """Detect and log an error, route to proper channel, attempt self-healing."""
        self._errors_detected += 1

        error_topic = self._route_error(domain)
        self._publish_to_eventbus(error_topic, {
            "event_type": error_type,
            "domain": domain,
            "details": details,
            "severity": details.get("severity", "ERROR"),
        })

        audit = self._record_audit(
            action=OperatorAction.ERROR_DETECT.value,
            domain=domain,
            status=OperatorStatus.COMPLETED.value,
            details={"error_type": error_type, "routed_to": error_topic, **details},
            correlation_id=correlation_id,
        )

        self._notify_teams(
            subject=f"Error Detected: {error_type} in {domain}",
            body=f"Error details: {details}. Routed to {error_topic}.",
            severity="ERROR",
        )

        healing_result = self._attempt_self_healing(error_type, domain, correlation_id)

        return {
            "error_detected": True,
            "error_type": error_type,
            "domain": domain,
            "routed_to": error_topic,
            "audit_id": audit.audit_id,
            "self_healing": healing_result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _route_error(self, domain: str) -> str:
        """Route error to the correct Service Bus topic."""
        domain_lower = domain.lower()
        for prefix, topic in ERROR_ROUTING_TABLE.items():
            if domain_lower.startswith(prefix) or prefix in domain_lower:
                return topic
        return "korenet-infrastructure-errors"

    # -- Self-Healing Workflows -------------------------------------------

    def _attempt_self_healing(
        self, error_type: str, domain: str, correlation_id: str = ""
    ) -> Dict[str, Any]:
        """Attempt self-healing for a detected error."""
        matching_action = None
        for action in self._self_healing_actions.values():
            if action.error_pattern == error_type and action.enabled:
                matching_action = action
                break

        if not matching_action:
            return {
                "attempted": False,
                "reason": f"No self-healing action registered for {error_type}",
            }

        self._record_audit(
            action=OperatorAction.SELF_HEAL.value,
            domain=domain,
            status=OperatorStatus.IN_PROGRESS.value,
            details={
                "healing_action_id": matching_action.action_id,
                "runbook_id": matching_action.runbook_id,
                "error_type": error_type,
            },
            correlation_id=correlation_id,
        )

        self._record_audit(
            action=OperatorAction.SELF_HEAL.value,
            domain=domain,
            status=OperatorStatus.AWAITING_APPROVAL.value,
            details={
                "healing_action_id": matching_action.action_id,
                "runbook_id": matching_action.runbook_id,
                "resolved": False,
                "confirmation_required": True,
            },
            correlation_id=correlation_id,
        )

        self._notify_teams(
            subject=f"Self-Healing Approval Required: {error_type}",
            body=(
                f"Proposed runbook {matching_action.runbook_id}. "
                f"Domain: {domain}."
            ),
            severity="WARNING",
        )

        return {
            "attempted": True,
            "action_id": matching_action.action_id,
            "runbook_id": matching_action.runbook_id,
            "resolved": False,
            "disposition": "RUNBOOK_CONFIRMATION_REQUIRED",
            "confirmation_required": True,
        }

    def register_self_healing_action(
        self,
        error_pattern: str,
        domain: str,
        runbook_id: str,
        description: str = "",
        max_retries: int = 3,
        backoff_seconds: float = 5.0,
        escalate_on_failure: bool = True,
    ) -> SelfHealingAction:
        """Register a new self-healing action."""
        action = SelfHealingAction(
            error_pattern=error_pattern,
            domain=domain,
            runbook_id=runbook_id,
            description=description,
            max_retries=max_retries,
            backoff_seconds=backoff_seconds,
            escalate_on_failure=escalate_on_failure,
        )
        self._self_healing_actions[action.action_id] = action

        self._record_audit(
            action=OperatorAction.SELF_HEAL.value,
            domain=domain,
            status=OperatorStatus.COMPLETED.value,
            details={
                "registered": True,
                "action_id": action.action_id,
                "error_pattern": error_pattern,
                "runbook_id": runbook_id,
            },
        )
        return action

    def list_self_healing_actions(self) -> List[Dict[str, Any]]:
        """List all registered self-healing actions."""
        return [a.to_dict() for a in self._self_healing_actions.values()]

    # -- Runbook Management -----------------------------------------------

    def trigger_runbook(
        self,
        runbook_id: str,
        parameters: Dict[str, Any],
        correlation_id: str = "",
    ) -> Dict[str, Any]:
        """Trigger a runbook execution (gated by confirmation protocol)."""
        if not correlation_id:
            correlation_id = uuid.uuid4().hex

        self._record_audit(
            action=OperatorAction.RUNBOOK_TRIGGER.value,
            domain=SystemDomain.INFRASTRUCTURE.value,
            status=OperatorStatus.IN_PROGRESS.value,
            details={"runbook_id": runbook_id, "parameters": parameters},
            correlation_id=correlation_id,
        )

        self._notify_teams(
            subject=f"Runbook Triggered: {runbook_id}",
            body=f"Parameters: {parameters}. Correlation: {correlation_id}.",
            severity="INFO",
        )

        return {
            "runbook_id": runbook_id,
            "correlation_id": correlation_id,
            "status": "PROPOSED",
            "executed": False,
            "confirmation_required": True,
            "confirmation_phrase": f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    # -- Approval Workflow ------------------------------------------------

    def request_approval(
        self,
        title: str,
        description: str,
        category: str = "NEW_SOFTWARE",
    ) -> ApprovalRequest:
        """Create an approval request for new software/integrations."""
        request = ApprovalRequest(
            title=title,
            description=description,
            category=category,
        )
        self._approval_requests[request.request_id] = request

        self._record_audit(
            action=OperatorAction.APPROVAL_REQUEST.value,
            domain=SystemDomain.INFRASTRUCTURE.value,
            status=OperatorStatus.AWAITING_APPROVAL.value,
            details=request.to_dict(),
        )

        self._notify_teams(
            subject=f"Approval Required: {title}",
            body=(
                f"Category: {category}\n"
                f"Description: {description}\n"
                f"Request ID: {request.request_id}\n"
                f"Reply YES to approve, NO to reject."
            ),
            severity="WARNING",
        )

        return request

    def process_approval(
        self,
        request_id: str,
        approved: bool,
        approved_by: str = "Bryan",
    ) -> Dict[str, Any]:
        """Process an approval decision."""
        request = self._approval_requests.get(request_id)
        if not request:
            return {"error": f"Approval request {request_id} not found"}

        request.status = "UNVERIFIED" if approved else "REJECTED"
        request.resolved_at = datetime.now(timezone.utc).isoformat()
        request.approved_by = approved_by

        self._record_audit(
            action=OperatorAction.APPROVAL_RECEIVED.value,
            domain=SystemDomain.INFRASTRUCTURE.value,
            status=request.status,
            details=request.to_dict(),
        )

        self._notify_teams(
            subject=f"Approval {'Granted' if approved else 'Denied'}: {request.title}",
            body=f"Decision by {approved_by}: {'YES' if approved else 'NO'}",
            severity="INFO",
        )

        return request.to_dict()

    def list_approval_requests(
        self, status_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """List approval requests with optional status filter."""
        requests = list(self._approval_requests.values())
        if status_filter:
            requests = [r for r in requests if r.status == status_filter.upper()]
        return [r.to_dict() for r in requests]

    # -- Orchestrator Control ---------------------------------------------

    def retry_orchestration(
        self,
        orchestration_id: str,
        max_retries: int = 3,
        correlation_id: str = "",
    ) -> Dict[str, Any]:
        """Retry a failed orchestration."""
        if not correlation_id:
            correlation_id = uuid.uuid4().hex

        self._record_audit(
            action=OperatorAction.ORCHESTRATOR_RETRY.value,
            domain=SystemDomain.ORCHESTRATOR.value,
            status=OperatorStatus.IN_PROGRESS.value,
            details={
                "orchestration_id": orchestration_id,
                "max_retries": max_retries,
            },
            correlation_id=correlation_id,
        )

        self._notify_teams(
            subject=f"Orchestration Retry: {orchestration_id}",
            body=f"Retrying with max {max_retries} attempts.",
            severity="INFO",
        )

        return {
            "orchestration_id": orchestration_id,
            "retry_initiated": True,
            "max_retries": max_retries,
            "correlation_id": correlation_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def cancel_orchestration(
        self,
        orchestration_id: str,
        reason: str = "Operator-initiated cancellation",
        correlation_id: str = "",
    ) -> Dict[str, Any]:
        """Cancel a stalled orchestration."""
        if not correlation_id:
            correlation_id = uuid.uuid4().hex

        self._record_audit(
            action=OperatorAction.ORCHESTRATOR_CANCEL.value,
            domain=SystemDomain.ORCHESTRATOR.value,
            status=OperatorStatus.COMPLETED.value,
            details={"orchestration_id": orchestration_id, "reason": reason},
            correlation_id=correlation_id,
        )

        return {
            "orchestration_id": orchestration_id,
            "cancelled": True,
            "reason": reason,
            "correlation_id": correlation_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    # -- Dashboard --------------------------------------------------------

    def get_dashboard(self) -> Dict[str, Any]:
        """Return comprehensive operator dashboard."""
        recent_audit = [e.to_dict() for e in self._audit_log[-20:]]
        recent_health = [h.to_dict() for h in self._health_history[-10:]]

        return {
            "service": "AutonomousOperator",
            "version": VERSION,
            "initialized_at": self._initialized_at,
            "operation_count": self._operation_count,
            "errors_detected": self._errors_detected,
            "errors_resolved": self._errors_resolved,
            "resolution_rate": (
                round(self._errors_resolved / self._errors_detected * 100, 1)
                if self._errors_detected > 0
                else 0.0
            ),
            "teams_notifications_sent": self._teams_notifications_sent,
            "self_healing_actions_registered": len(self._self_healing_actions),
            "pending_approvals": sum(
                1 for r in self._approval_requests.values()
                if r.status == "AWAITING_APPROVAL"
            ),
            "recent_audit": recent_audit,
            "recent_health": recent_health,
            "monitored_topics": MONITORED_ERROR_TOPICS,
            "health_endpoints": self._health_endpoints,
            "omega_final": {
                "mode": "OMEGAFINAL",
                "execution_mode": "human-rbac-and-bpm",
                "fan_out": ["servicebus", "teams", "mcp", "fabric", "koremesh"],
                "state_change_gate": "PNR_AND_CONFIRMATION_REQUIRED",
                "deployment_state": "RUNTIME_EVIDENCE_REQUIRED",
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    @property
    def monitored_system_count(self) -> int:
        return len(self._health_endpoints)

    def get_audit_log(
        self,
        limit: int = 50,
        domain: Optional[str] = None,
        action: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Return audit log entries with optional filtering."""
        entries = list(self._audit_log)
        if domain:
            entries = [e for e in entries if e.domain == domain]
        if action:
            entries = [e for e in entries if e.action == action]
        return [e.to_dict() for e in entries[-limit:]]
