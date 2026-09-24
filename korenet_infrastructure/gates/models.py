"""Domain models for the KoreNet Gate Control System.

Every model here is immutable. A decision, once produced, is a durable record
that can be serialised into an audit event without further mutation.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Iterable, Mapping, Sequence

AUDIT_SOURCE = "korenet.gates"


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _utcnow_iso() -> str:
    return _utcnow().isoformat()


def parse_ts(value: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp, returning None when unusable.

    A naive timestamp is interpreted as UTC rather than rejected, because
    upstream systems in this fleet emit both forms.
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _opt_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _opt_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


class GateType(str, Enum):
    """The seven configurable gate domains."""

    HUMAN_APPROVAL = "human_approval"
    RISK = "risk"
    TREASURY = "treasury"
    TRADING = "trading"
    COMPLIANCE = "compliance"
    SECURITY = "security"
    PRODUCTION = "production"

    @classmethod
    def parse(cls, value: Any) -> "GateType | None":
        if isinstance(value, cls):
            return value
        text = _opt_str(value)
        if text is None:
            return None
        try:
            return cls(text.lower())
        except ValueError:
            return None


class GateMode(str, Enum):
    """Operating mode of a single gate."""

    OPEN = "open"
    CLOSED = "closed"
    APPROVAL_REQUIRED = "approval_required"
    EMERGENCY_OVERRIDE = "emergency_override"

    @classmethod
    def parse(cls, value: Any) -> "GateMode | None":
        if isinstance(value, cls):
            return value
        text = _opt_str(value)
        if text is None:
            return None
        try:
            return cls(text.lower())
        except ValueError:
            return None


class Verdict(str, Enum):
    """Outcome of evaluating a gate or a chain of gates."""

    ALLOW = "allow"
    DENY = "deny"
    PENDING_APPROVAL = "pending_approval"


class Reason(str, Enum):
    """Machine-readable justification for a gate verdict."""

    MODE_OPEN = "mode_open"
    MODE_CLOSED = "mode_closed"
    UNKNOWN_GATE = "unknown_gate"
    UNKNOWN_MODE = "unknown_mode"
    NO_POLICY = "no_policy"

    APPROVAL_MISSING = "approval_missing"
    APPROVAL_INSUFFICIENT = "approval_insufficient"
    APPROVAL_EXPIRED = "approval_expired"
    APPROVAL_REVOKED = "approval_revoked"
    APPROVER_NOT_AUTHORISED = "approver_not_authorised"
    SEGREGATION_OF_DUTIES = "segregation_of_duties_violation"
    DUPLICATE_APPROVER = "duplicate_approver"
    APPROVAL_SATISFIED = "approval_satisfied"

    OVERRIDE_FORBIDDEN = "override_forbidden"
    OVERRIDE_MISSING = "override_missing"
    OVERRIDE_EXPIRED = "override_expired"
    OVERRIDE_PRINCIPAL_NOT_AUTHORISED = "override_principal_not_authorised"
    OVERRIDE_JUSTIFICATION_TOO_SHORT = "override_justification_too_short"
    OVERRIDE_ACCEPTED = "override_accepted"

    CONFIRMATION_PHRASE_MISSING = "confirmation_phrase_missing"
    CONFIRMATION_PHRASE_MISMATCH = "confirmation_phrase_mismatch"

    PNR_NOT_ARMED = "pnr_not_armed"
    PNR_KILL_SWITCH_ARMED = "pnr_kill_switch_armed"
    PNR_UNAVAILABLE = "pnr_unavailable"

    RISK_SCORE_EXCEEDED = "risk_score_exceeded"
    AMOUNT_EXCEEDED = "amount_exceeded"


@dataclass(frozen=True, slots=True)
class Approval:
    """A single human approval presented against a gate."""

    approver_id: str
    gate: GateType
    granted_at: datetime = field(default_factory=_utcnow)
    expires_at: datetime | None = None
    revoked: bool = False
    justification: str | None = None

    def is_expired(self, now: datetime | None = None) -> bool:
        if self.expires_at is None:
            return False
        return (now or _utcnow()) >= self.expires_at

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "Approval | None":
        approver = _opt_str(raw.get("approver_id") or raw.get("approverId"))
        gate = GateType.parse(raw.get("gate"))
        if approver is None or gate is None:
            return None
        return cls(
            approver_id=approver,
            gate=gate,
            granted_at=parse_ts(raw.get("granted_at") or raw.get("grantedAt"))
            or _utcnow(),
            expires_at=parse_ts(raw.get("expires_at") or raw.get("expiresAt")),
            revoked=bool(raw.get("revoked", False)),
            justification=_opt_str(raw.get("justification")),
        )


@dataclass(frozen=True, slots=True)
class EmergencyOverride:
    """A break-glass override presented against a gate."""

    principal_id: str
    justification: str
    issued_at: datetime = field(default_factory=_utcnow)
    expires_at: datetime | None = None
    ticket_ref: str | None = None

    def is_expired(self, now: datetime | None = None) -> bool:
        if self.expires_at is None:
            return False
        return (now or _utcnow()) >= self.expires_at

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "EmergencyOverride | None":
        principal = _opt_str(raw.get("principal_id") or raw.get("principalId"))
        if principal is None:
            return None
        return cls(
            principal_id=principal,
            justification=_opt_str(raw.get("justification")) or "",
            issued_at=parse_ts(raw.get("issued_at") or raw.get("issuedAt"))
            or _utcnow(),
            expires_at=parse_ts(raw.get("expires_at") or raw.get("expiresAt")),
            ticket_ref=_opt_str(raw.get("ticket_ref") or raw.get("ticketRef")),
        )


@dataclass(frozen=True, slots=True)
class PnrState:
    """Snapshot of the PNR go-live preflight."""

    state: str
    kill_switch_armed: bool
    observed_at: datetime = field(default_factory=_utcnow)
    reachable: bool = True

    def is_armed(self) -> bool:
        return self.reachable and self.state.strip().lower() == "armed"

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "PnrState":
        return cls(
            state=_opt_str(raw.get("state")) or "unknown",
            kill_switch_armed=bool(
                raw.get("kill_switch_armed", raw.get("killSwitchArmed", True))
            ),
            observed_at=parse_ts(raw.get("observed_at") or raw.get("observedAt"))
            or _utcnow(),
            reachable=bool(raw.get("reachable", True)),
        )


@dataclass(frozen=True, slots=True)
class GateRequest:
    """A request to pass one or more gates.

    ``requester_id`` is required for segregation-of-duties checks; a request
    without it can never satisfy an approval gate.
    """

    action: str
    requester_id: str
    correlation_id: str
    gates: Sequence[GateType] = ()
    approvals: Sequence[Approval] = ()
    override: EmergencyOverride | None = None
    confirmation_phrase: str | None = None
    runbook_id: str | None = None
    pnr: PnrState | None = None
    risk_score: float | None = None
    amount: float | None = None
    currency: str | None = None
    tenant_id: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "GateRequest":
        gates = tuple(
            g
            for g in (GateType.parse(x) for x in raw.get("gates", ()))
            if g is not None
        )
        approvals = tuple(
            a
            for a in (
                Approval.from_dict(x)
                for x in raw.get("approvals", ())
                if isinstance(x, Mapping)
            )
            if a is not None
        )
        override_raw = raw.get("override")
        pnr_raw = raw.get("pnr")
        return cls(
            action=_opt_str(raw.get("action")) or "",
            requester_id=_opt_str(raw.get("requester_id") or raw.get("requesterId"))
            or "",
            correlation_id=_opt_str(
                raw.get("correlation_id") or raw.get("correlationId")
            )
            or "",
            gates=gates,
            approvals=approvals,
            override=(
                EmergencyOverride.from_dict(override_raw)
                if isinstance(override_raw, Mapping)
                else None
            ),
            confirmation_phrase=_opt_str(
                raw.get("confirmation_phrase") or raw.get("confirmationPhrase")
            ),
            runbook_id=_opt_str(raw.get("runbook_id") or raw.get("runbookId")),
            pnr=PnrState.from_dict(pnr_raw) if isinstance(pnr_raw, Mapping) else None,
            risk_score=_opt_float(raw.get("risk_score") or raw.get("riskScore")),
            amount=_opt_float(raw.get("amount")),
            currency=_opt_str(raw.get("currency")),
            tenant_id=_opt_str(raw.get("tenant_id") or raw.get("tenantId")),
            metadata=dict(raw.get("metadata") or {}),
        )


@dataclass(frozen=True, slots=True)
class GateResult:
    """Verdict for one gate."""

    gate: GateType
    mode: GateMode | None
    verdict: Verdict
    reasons: tuple[Reason, ...] = ()
    detail: Mapping[str, Any] = field(default_factory=dict)

    @property
    def allowed(self) -> bool:
        return self.verdict is Verdict.ALLOW


@dataclass(frozen=True, slots=True)
class GateDecision:
    """Aggregate decision across every gate in a request.

    The chain is a fail-closed conjunction: the decision is ``ALLOW`` only when
    every individual gate allowed. Any ``DENY`` dominates; otherwise any
    ``PENDING_APPROVAL`` yields ``PENDING_APPROVAL``.
    """

    verdict: Verdict
    action: str
    correlation_id: str
    requester_id: str
    results: tuple[GateResult, ...] = ()
    evaluated_at: str = field(default_factory=_utcnow_iso)
    tenant_id: str | None = None

    @property
    def allowed(self) -> bool:
        return self.verdict is Verdict.ALLOW

    @property
    def denied_gates(self) -> tuple[GateType, ...]:
        return tuple(r.gate for r in self.results if r.verdict is Verdict.DENY)

    @property
    def reasons(self) -> tuple[Reason, ...]:
        seen: list[Reason] = []
        for result in self.results:
            for reason in result.reasons:
                if reason not in seen:
                    seen.append(reason)
        return tuple(seen)

    def to_dict(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict.value,
            "allowed": self.allowed,
            "action": self.action,
            "correlationId": self.correlation_id,
            "requesterId": self.requester_id,
            "tenantId": self.tenant_id,
            "evaluatedAt": self.evaluated_at,
            "deniedGates": [g.value for g in self.denied_gates],
            "results": [
                {
                    "gate": r.gate.value,
                    "mode": r.mode.value if r.mode else None,
                    "verdict": r.verdict.value,
                    "reasons": [x.value for x in r.reasons],
                    "detail": dict(r.detail),
                }
                for r in self.results
            ],
        }

    def to_audit_event(self) -> dict[str, Any]:
        """Render the EventBus envelope for this decision.

        Severity is HIGH for a denial so that a blocked privileged action is
        never filtered out of the audit stream as routine noise.
        """
        return {
            "correlationId": self.correlation_id,
            "severity": "HIGH" if self.verdict is Verdict.DENY else "LOW",
            "topic": "korenet-compliance-errors",
            "source": AUDIT_SOURCE,
            "timestamp": self.evaluated_at,
            "eventType": "gate.decision",
            "decision": self.to_dict(),
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), separators=(",", ":"), sort_keys=True)


def aggregate_verdicts(verdicts: Iterable[Verdict]) -> Verdict:
    """Fail-closed conjunction over a chain of verdicts.

    An empty chain denies: passing no gates is not the same as passing all of
    them.
    """
    materialised = tuple(verdicts)
    if not materialised:
        return Verdict.DENY
    if any(v is Verdict.DENY for v in materialised):
        return Verdict.DENY
    if any(v is Verdict.PENDING_APPROVAL for v in materialised):
        return Verdict.PENDING_APPROVAL
    return Verdict.ALLOW
