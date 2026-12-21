"""Benjii Prime runtime — canonical domain objects.

Pure standard library. These are the immutable/serialisable domain objects that
flow through the Benjii Prime runtime loop (Inbound Event -> Normalization ->
Brain -> Policy -> Approval Check -> Break-Glass Check -> Execute -> Audit ->
EventBus -> Notification -> Metrics).

Every object is a frozen/serialisable dataclass with a ``to_dict`` so it can be
placed verbatim onto the EventBus envelope, the append-only audit trail, or an
HTTP response without any silent field loss (NO_SILENT_FAILURES). Timestamps are
timezone-aware UTC ISO-8601.

No I/O, no external dependencies — fully offline testable.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Mapping, Optional, Sequence

__all__ = [
    "RiskLevel",
    "Environment",
    "ApprovalStatus",
    "ExecutionStatus",
    "SimulationPhase",
    "SuiteOutcome",
    "CommandClass",
    "utcnow",
    "new_id",
    "iso",
    "EventEnvelope",
    "Decision",
    "PolicyDecision",
    "ApprovalRequest",
    "ApprovalDecision",
    "ApprovalState",
    "BreakGlassState",
    "ExecutionResult",
    "SimulationPhaseResult",
    "SimulationSuiteResult",
    "AuditRecord",
    "DeploymentReadinessReport",
    "ReleasePlan",
    "CanaryValidationResult",
    "RollbackPlan",
]


# --------------------------------------------------------------------------- enums
class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Environment(str, Enum):
    DEV = "dev"
    STAGING = "staging"
    PRODUCTION = "production"


class ApprovalStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class ExecutionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
    PENDING_APPROVAL = "PENDING_APPROVAL"


class SimulationPhase(str, Enum):
    EXTREME_LIMITS = "EXTREME_LIMITS"
    REAL_WORLD_BEHAVIOR = "REAL_WORLD_BEHAVIOR"
    FINANCIAL_CLOSE = "FINANCIAL_CLOSE"


class SuiteOutcome(str, Enum):
    PASS = "PASS"
    CONDITIONAL_PASS = "CONDITIONAL_PASS"
    FAIL = "FAIL"


class CommandClass(str, Enum):
    """Inbound command classes accepted by the Teams/Graph/command bridge."""

    RUN_EXTREME_SIMULATION = "RUN_EXTREME_SIMULATION"
    RUN_REAL_WORLD = "RUN_REAL_WORLD"
    RUN_FINANCIAL_CLOSE = "RUN_FINANCIAL_CLOSE"
    RUN_FULL_SIMULATION_SUITE = "RUN_FULL_SIMULATION_SUITE"
    HOLD_PAYMENT = "HOLD_PAYMENT"
    RELEASE_PAYMENT = "RELEASE_PAYMENT"
    LOCK_VAULT = "LOCK_VAULT"
    REROUTE_TRAFFIC = "REROUTE_TRAFFIC"
    ACTIVATE_BREAK_GLASS = "ACTIVATE_BREAK_GLASS"
    DEACTIVATE_BREAK_GLASS = "DEACTIVATE_BREAK_GLASS"
    REQUEST_APPROVAL = "REQUEST_APPROVAL"
    APPROVAL_GRANTED = "APPROVAL_GRANTED"
    APPROVAL_REJECTED = "APPROVAL_REJECTED"
    VALIDATE_DEPLOYMENT_READINESS = "VALIDATE_DEPLOYMENT_READINESS"
    PREPARE_PROD_RELEASE = "PREPARE_PROD_RELEASE"
    VALIDATE_CANARY = "VALIDATE_CANARY"
    EXECUTE_ROLLBACK_PLAN = "EXECUTE_ROLLBACK_PLAN"


# ----------------------------------------------------------------------- helpers
def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str = "evt") -> str:
    return f"{prefix}-{uuid.uuid4().hex}"


def iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.astimezone(timezone.utc).isoformat() if dt else None


def _enum_value(v: Any) -> Any:
    return v.value if isinstance(v, Enum) else v


def _clean(d: Mapping[str, Any]) -> Dict[str, Any]:
    """Serialise a dataclass dict: enums -> value, datetimes -> iso."""
    out: Dict[str, Any] = {}
    for k, v in d.items():
        if isinstance(v, Enum):
            out[k] = v.value
        elif isinstance(v, datetime):
            out[k] = iso(v)
        elif isinstance(v, (list, tuple)):
            out[k] = [_enum_value(x) for x in v]
        elif isinstance(v, dict):
            out[k] = _clean(v)
        else:
            out[k] = v
    return out


# ----------------------------------------------------------------------- objects
@dataclass(frozen=True)
class EventEnvelope:
    """Structured transport envelope for every event on the EventBus."""

    event_id: str
    correlation_id: str
    topic: str
    event_type: str
    payload: Dict[str, Any] = field(default_factory=dict)
    source: str = "benjii-prime"
    timestamp: datetime = field(default_factory=utcnow)
    causation_id: Optional[str] = None
    severity: str = "INFO"

    @classmethod
    def create(
        cls,
        topic: str,
        event_type: str,
        payload: Optional[Mapping[str, Any]] = None,
        *,
        correlation_id: Optional[str] = None,
        causation_id: Optional[str] = None,
        source: str = "benjii-prime",
        severity: str = "INFO",
    ) -> "EventEnvelope":
        return cls(
            event_id=new_id("evt"),
            correlation_id=correlation_id or new_id("cor"),
            topic=topic,
            event_type=event_type,
            payload=dict(payload or {}),
            source=source,
            causation_id=causation_id,
            severity=severity,
        )

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))


@dataclass(frozen=True)
class Decision:
    """The Brain's mapping of a normalized event to an intended internal action."""

    decision_id: str
    correlation_id: str
    source_event_id: str
    action_name: str
    command_class: str
    params: Dict[str, Any] = field(default_factory=dict)
    rationale: str = ""
    timestamp: datetime = field(default_factory=utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))


@dataclass(frozen=True)
class PolicyDecision:
    """Result of the Policy Engine evaluating an intended action."""

    allowed: bool
    reason: str
    risk: RiskLevel
    requires_approval: bool
    required_approvals: Sequence[str]
    hard_stop: bool
    action_name: str = ""
    environment: str = ""
    safe_mode: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "allowed": self.allowed,
            "reason": self.reason,
            "risk": self.risk.value,
            "requiresApproval": self.requires_approval,
            "requiredApprovals": list(self.required_approvals),
            "hardStop": self.hard_stop,
            "actionName": self.action_name,
            "environment": self.environment,
            "safeMode": self.safe_mode,
        }


@dataclass(frozen=True)
class ApprovalRequest:
    action_id: str
    correlation_id: str
    action_name: str
    source_event_id: str
    requested_by: str
    requested_at: datetime
    expires_at: datetime
    required_approvals: Sequence[str]
    params: Dict[str, Any] = field(default_factory=dict)
    comments: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))


@dataclass(frozen=True)
class ApprovalDecision:
    action_id: str
    correlation_id: str
    approver: str
    approver_role: str
    granted: bool
    reason: str = ""
    decided_at: datetime = field(default_factory=utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))


@dataclass
class ApprovalState:
    """Mutable tracking state for a pending approval (dedup + role aware)."""

    action_id: str
    correlation_id: str
    action_name: str
    source_event_id: str
    requested_by: str
    requested_at: datetime
    expires_at: datetime
    required_approvals: List[str]
    params: Dict[str, Any] = field(default_factory=dict)
    status: ApprovalStatus = ApprovalStatus.PENDING
    approvers_received: Dict[str, ApprovalDecision] = field(default_factory=dict)
    rejection: Optional[ApprovalDecision] = None

    def is_expired(self, now: Optional[datetime] = None) -> bool:
        return (now or utcnow()) >= self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        return {
            "actionId": self.action_id,
            "correlationId": self.correlation_id,
            "actionName": self.action_name,
            "sourceEventId": self.source_event_id,
            "requestedBy": self.requested_by,
            "requestedAt": iso(self.requested_at),
            "expiresAt": iso(self.expires_at),
            "requiredApprovals": list(self.required_approvals),
            "approversReceived": {
                role: d.to_dict() for role, d in self.approvers_received.items()
            },
            "approvalStatus": self.status.value,
            "rejection": self.rejection.to_dict() if self.rejection else None,
            "params": self.params,
        }


@dataclass
class BreakGlassState:
    active: bool = False
    activated_by: Optional[str] = None
    reason: Optional[str] = None
    activated_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    correlation_id: Optional[str] = None
    deactivated_by: Optional[str] = None
    deactivated_at: Optional[datetime] = None

    def is_active(self, now: Optional[datetime] = None) -> bool:
        if not self.active or self.expires_at is None:
            return False
        return (now or utcnow()) < self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))


@dataclass(frozen=True)
class ExecutionResult:
    execution_id: str
    correlation_id: str
    action_name: str
    agent: str
    status: ExecutionStatus
    detail: str = ""
    break_glass: bool = False
    output: Dict[str, Any] = field(default_factory=dict)
    started_at: datetime = field(default_factory=utcnow)
    finished_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))


@dataclass(frozen=True)
class SimulationPhaseResult:
    phase: SimulationPhase
    passed: bool
    metrics: Dict[str, Any] = field(default_factory=dict)
    findings: Sequence[str] = field(default_factory=list)
    correlation_id: str = ""
    started_at: datetime = field(default_factory=utcnow)
    finished_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))


@dataclass(frozen=True)
class SimulationSuiteResult:
    outcome: SuiteOutcome
    phases: Sequence[SimulationPhaseResult]
    correlation_id: str = ""
    summary: str = ""
    started_at: datetime = field(default_factory=utcnow)
    finished_at: Optional[datetime] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "outcome": self.outcome.value,
            "summary": self.summary,
            "correlationId": self.correlation_id,
            "startedAt": iso(self.started_at),
            "finishedAt": iso(self.finished_at),
            "phases": [p.to_dict() for p in self.phases],
        }


@dataclass(frozen=True)
class AuditRecord:
    """Append-only audit record. ``prev_hash``/``record_hash`` chain the trail.

    When the trail runs under the Sovereign Quantum Global Audit (SQGA), each
    record additionally carries a LICK-HMAC signature over its ``record_hash``
    (``sqga_signature`` + ``sqga_timestamp`` + ``sqga_nonce``) and the KoreChain
    GENESIS-07 anchor (``chain_index`` + ``chain_block_hash``) proving it was
    committed to the tamper-evident, quantum-resistant audit plane.
    """

    index: int
    record_id: str
    correlation_id: str
    category: str
    action: str
    detail: Dict[str, Any]
    actor: str
    timestamp: datetime
    prev_hash: str
    record_hash: str
    sqga_signature: Optional[str] = None
    sqga_timestamp: Optional[str] = None
    sqga_nonce: Optional[str] = None
    chain_index: Optional[int] = None
    chain_block_hash: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))


@dataclass(frozen=True)
class DeploymentReadinessReport:
    ready: bool
    cluster: str
    namespace: str
    release_name: str
    checks: Sequence[Dict[str, Any]]
    blocking_failures: Sequence[str]
    warnings: Sequence[str] = field(default_factory=list)
    correlation_id: str = ""
    generated_at: datetime = field(default_factory=utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))


@dataclass(frozen=True)
class ReleasePlan:
    release_id: str
    cluster: str
    namespace: str
    release_name: str
    image_tag: str
    strategy: str
    steps: Sequence[Dict[str, Any]]
    approval_gates: Sequence[str]
    correlation_id: str = ""
    generated_at: datetime = field(default_factory=utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))


@dataclass(frozen=True)
class CanaryValidationResult:
    release_id: str
    healthy: bool
    canary_weight: int
    checks: Sequence[Dict[str, Any]]
    failures: Sequence[str]
    recommendation: str
    correlation_id: str = ""
    generated_at: datetime = field(default_factory=utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))


@dataclass(frozen=True)
class RollbackPlan:
    release_id: str
    cluster: str
    namespace: str
    release_name: str
    previous_revision: str
    trigger_criteria: Sequence[str]
    steps: Sequence[Dict[str, Any]]
    correlation_id: str = ""
    generated_at: datetime = field(default_factory=utcnow)

    def to_dict(self) -> Dict[str, Any]:
        return _clean(asdict(self))
