"""BankOperationsMessagingGateway — bidirectional ops fabric (§27-§33,
§44-§46, §49-§55).

KoreNet Service Bus → Bank Agent → bank-approved interface (API / webhook /
case management / secure messaging). The bank never needs its own Service
Bus (§29).

Critical rules enforced here:
* §33/§52 — a bank ops reply of POSTED/RESOLVED is recorded as
  BANK_REPORTED_*; it never advances a vector leg by itself.
* §55 — operational/evidence messaging never creates a payment. This module
  has no financial-instruction verb in its vocabulary at all.
* §31 — one underlying problem dedupes to one case.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

OPS_DESTINATIONS = (
    "BANK_OPERATIONS",
    "PAYMENTS_OPERATIONS",
    "TREASURY_OPERATIONS",
    "SETTLEMENT_OPERATIONS",
    "RECONCILIATION",
    "TECHNOLOGY_OPERATIONS",
    "MANAGEMENT",
    "COMPLIANCE",
    "RISK",
    "FRAUD_OPERATIONS",
    "RELATIONSHIP_MANAGEMENT",
    "LEGAL",
)

# §30 — the complete operational vocabulary. No instruction verbs by design.
MESSAGE_TYPES = (
    "STATUS_REQUEST",
    "EVIDENCE_REQUEST",
    "INVESTIGATION_REQUEST",
    "ACCESS_REQUEST",
    "SLA_WARNING",
    "SLA_BREACH",
    "PAYMENT_EXCEPTION",
    "SETTLEMENT_EXCEPTION",
    "GL_POSTING_EXCEPTION",
    "VISIBILITY_EXCEPTION",
    "AVAILABILITY_EXCEPTION",
    "HOLD_QUERY",
    "RECONCILIATION_BREAK",
    "NOSTRO_BREAK",
    "SUSPENSE_EXCEPTION",
    "COMPLIANCE_QUERY",
    "RISK_QUERY",
    "INCIDENT",
    "ESCALATION",
    "RESOLUTION",
    "CASE_CLOSURE",
)

# §32 bank replies.
REPLY_STATES = (
    "ACKNOWLEDGED",
    "ASSIGNED",
    "IN_PROGRESS",
    "MORE_INFORMATION_REQUIRED",
    "UNDER_INVESTIGATION",
    "COMPLIANCE_REVIEW",
    "RISK_REVIEW",
    "TECHNICAL_ISSUE",
    "POSTING_REPORTED",
    "HOLD_CONFIRMED",
    "HOLD_RELEASED",
    "EVIDENCE_PROVIDED",
    "RESOLVED",
    "ESCALATED",
)

# §51 escalation routing — problem ownership decides destination.
_PROBLEM_DESTINATION = {
    "GL_POSTING_EXCEPTION": "PAYMENTS_OPERATIONS",
    "PAYMENT_EXCEPTION": "PAYMENTS_OPERATIONS",
    "SETTLEMENT_EXCEPTION": "TREASURY_OPERATIONS",
    "NOSTRO_BREAK": "TREASURY_OPERATIONS",
    "EVIDENCE_REQUEST": "TECHNOLOGY_OPERATIONS",
    "ACCESS_REQUEST": "TECHNOLOGY_OPERATIONS",
    "HOLD_QUERY": "RISK",
    "COMPLIANCE_QUERY": "COMPLIANCE",
    "RISK_QUERY": "RISK",
    "SUSPENSE_EXCEPTION": "PAYMENTS_OPERATIONS",
    "RECONCILIATION_BREAK": "RECONCILIATION",
    "INCIDENT": "MANAGEMENT",
    "ESCALATION": "MANAGEMENT",
}


def route_for_problem(message_type: str, *, systemic: bool = False) -> str:
    if systemic:
        return "MANAGEMENT"
    return _PROBLEM_DESTINATION.get(message_type, "BANK_OPERATIONS")


# §50 operational SLA segments.
OPS_SLA_SEGMENTS = (
    "messageToGateway",
    "gatewayToBank",
    "bankToAcknowledgement",
    "acknowledgementToFirstResponse",
    "firstResponseToResolution",
)

# Ops-channel delivery states (§57 command-centre columns).
REQUEST_STAGES = (
    "REQUESTED",
    "BANK_AGENT_RECEIVED",
    "BANK_QUERY_EXECUTED",
    "EVIDENCE_RECEIVED",
    "OVERDUE",
    "OPS_FALLBACK",
    "ACCESS_GAP",
)


@dataclass(frozen=True)
class OpsMessage:
    message_id: str
    message_type: str
    destination: str
    case_id: str
    kore_id: Optional[str]
    uetr: Optional[str]
    correlation_id: str
    bank_reference: Optional[str]
    payload: Mapping[str, Any]
    sent_at: str
    channel: str  # SERVICE_BUS | BANK_API | WEBHOOK | CASE_MANAGEMENT | SECURE_MESSAGING


@dataclass
class OpsCase:
    """One underlying problem → one case (§31). Bank replies are correlated
    here; their assertions are recorded, never trusted as finality."""

    case_id: str
    problem_key: str
    bank: str
    message_type: str
    destination: str
    opened_at: str
    kore_id: Optional[str] = None
    uetr: Optional[str] = None
    replies: List[Dict[str, Any]] = field(default_factory=list)
    state: str = "OPEN"  # OPEN | BANK_REPORTED_RESOLVED_PENDING_VERIFICATION | VERIFIED_CLOSED | CLOSED_UNRESOLVED
    sla_marks: Dict[str, str] = field(default_factory=dict)

    def record_reply(self, reply_state: str, *, at: str, detail: str = "") -> str:
        """§33/§52 — classify the reply honestly."""
        if reply_state not in REPLY_STATES:
            raise ValueError(f"unknown reply state {reply_state}")
        segment = "bankToAcknowledgement" if reply_state == "ACKNOWLEDGED" else "acknowledgementToFirstResponse"
        self.sla_marks.setdefault(segment, at)
        self.replies.append({"state": reply_state, "at": at, "detail": detail})
        if self.state in ("VERIFIED_CLOSED", "CLOSED_UNRESOLVED"):
            return self.state
        if reply_state == "RESOLVED":
            # Resolved-by-assertion is NOT closed — verification required.
            self.state = "BANK_REPORTED_RESOLVED_PENDING_VERIFICATION"
            return "BANK_REPORTED_RESOLVED_PENDING_VERIFICATION"
        if reply_state in ("ACKNOWLEDGED", "ASSIGNED", "IN_PROGRESS",
                           "UNDER_INVESTIGATION", "COMPLIANCE_REVIEW",
                           "RISK_REVIEW", "TECHNICAL_ISSUE",
                           "MORE_INFORMATION_REQUIRED", "ESCALATED"):
            self.state = "OPEN"
        return self.state

    def close(self, *, verified: bool, actor: str, at: Optional[str] = None) -> bool:
        """§52 — close only after evidence verifies remediation, or an
        explicit unresolved-exception closure."""
        if self.state in ("VERIFIED_CLOSED", "CLOSED_UNRESOLVED"):
            return False
        stamp = at or datetime.now(timezone.utc).isoformat()
        self.state = "VERIFIED_CLOSED" if verified else "CLOSED_UNRESOLVED"
        self.sla_marks["closedAt"] = stamp
        self.sla_marks["closedBy"] = actor
        return True

    def mark_sla(self, segment: str, at: str, *, first_only: bool = False) -> None:
        if self.state in ("VERIFIED_CLOSED", "CLOSED_UNRESOLVED"):
            return
        if first_only:
            self.sla_marks.setdefault(segment, at)
        else:
            self.sla_marks[segment] = at

    def as_dict(self) -> Dict[str, Any]:
        return {
            "caseId": self.case_id,
            "problemKey": self.problem_key,
            "bank": self.bank,
            "messageType": self.message_type,
            "destination": self.destination,
            "state": self.state,
            "openedAt": self.opened_at,
            "koreId": self.kore_id,
            "uetr": self.uetr,
            "replies": list(self.replies),
            "slaMarks": dict(self.sla_marks),
        }


class BankOperationsMessagingGateway:
    """Ops-channel abstraction. The transport (Service Bus via Bank Agent →
    bank-approved interface) is pluggable; the audit + dedup semantics are
    enforced here regardless of transport."""

    def __init__(self, sender=None, *, case_register=None) -> None:
        self._sender = sender  # callable(OpsMessage) -> receipt dict | None
        self._case_register = case_register
        self._messages: List[OpsMessage] = []
        self._cases: Dict[str, OpsCase] = {}
        self._by_problem: Dict[str, str] = {}

    def _register(self):
        register = self._case_register() if callable(self._case_register) else self._case_register
        if self._case_register is not None and register is None:
            raise RuntimeError("Operations case register is unavailable")
        return register

    def _all_cases(self) -> List[OpsCase]:
        register = self._register()
        return register.all() if register is not None else list(self._cases.values())

    # ------------------------------------------------------------- outbound
    def send(
        self,
        message_type: str,
        *,
        bank: str,
        problem_key: str,
        payload: Mapping[str, Any],
        destination: Optional[str] = None,
        channel: str = "SERVICE_BUS",
        payment: Optional[Mapping[str, Any]] = None,
        systemic: bool = False,
    ) -> Tuple[OpsMessage, OpsCase]:
        if message_type not in MESSAGE_TYPES:
            raise ValueError(f"unknown ops message type {message_type}")
        dest = destination or route_for_problem(message_type, systemic=systemic)
        if dest not in OPS_DESTINATIONS:
            raise ValueError(f"unknown ops destination {dest}")
        case = self._case_for(problem_key, bank, message_type, dest, payment or {})
        msg = OpsMessage(
            message_id=f"OPM-{uuid.uuid4().hex[:12].upper()}",
            message_type=message_type,
            destination=dest,
            case_id=case.case_id,
            kore_id=(payment or {}).get("kore_id"),
            uetr=(payment or {}).get("uetr"),
            correlation_id=str((payment or {}).get("correlation_id") or (payment or {}).get("uetr") or problem_key),
            bank_reference=(payment or {}).get("bank_reference"),
            payload=dict(payload),
            sent_at=datetime.now(timezone.utc).isoformat(),
            channel=channel,
        )
        case.mark_sla("messageToGateway", msg.sent_at, first_only=True)
        if self._sender:
            receipt = self._sender(msg) or {}
            if receipt.get("delivered_at"):
                case.mark_sla("gatewayToBank", receipt["delivered_at"])
        self._messages.append(msg)
        return msg, case

    def _case_for(
        self,
        problem_key: str,
        bank: str,
        message_type: str,
        dest: str,
        payment: Mapping[str, Any],
    ) -> OpsCase:
        """§31 — dedupe: same underlying problem keeps the same case."""
        register = self._register()
        if register is not None:
            return register.open(problem_key, bank=bank, message_type=message_type,
                                 destination=dest, payment=payment)
        existing = self._by_problem.get(problem_key)
        if existing:
            return self._cases[existing]
        case = OpsCase(
            case_id=f"BOPS-{len(self._cases) + 1:06d}",
            problem_key=problem_key,
            bank=bank,
            message_type=message_type,
            destination=dest,
            opened_at=datetime.now(timezone.utc).isoformat(),
            kore_id=payment.get("kore_id"),
            uetr=payment.get("uetr"),
        )
        self._cases[case.case_id] = case
        self._by_problem[problem_key] = case.case_id
        return case

    # ------------------------------------------------------------- inbound
    def receive_reply(
        self,
        case_id: str,
        reply_state: str,
        *,
        detail: str = "",
        at: Optional[str] = None,
    ) -> str:
        """Correlate a bank reply; returns the honest case state."""
        if reply_state not in REPLY_STATES:
            raise ValueError(f"unknown reply state {reply_state}")
        case = self.case(case_id)
        if case is None:
            raise KeyError(f"no case {case_id}")
        stamp = at or datetime.now(timezone.utc).isoformat()
        return case.record_reply(reply_state, at=stamp, detail=detail)

    def verify_case_closure(self, case_id: str, *, verified: bool, actor: str) -> bool:
        case = self.case(case_id)
        if case is None:
            raise KeyError(f"no case {case_id}")
        return case.close(verified=verified, actor=actor)

    # ---------------------------------------------------------------- view
    def case(self, case_id: str) -> Optional[OpsCase]:
        register = self._register()
        if register is not None:
            return register.get(case_id)
        return self._cases.get(case_id)

    def open_cases(self) -> List[OpsCase]:
        return [
            c
            for c in self._all_cases()
            if c.state not in ("VERIFIED_CLOSED", "CLOSED_UNRESOLVED")
        ]

    def digest(self) -> Dict[str, Any]:
        """§58 command-centre payload."""
        cases = self._all_cases()
        return {
            "cases": [c.as_dict() for c in cases],
            "openCount": sum(c.state not in ("VERIFIED_CLOSED", "CLOSED_UNRESOLVED") for c in cases),
            "pendingVerification": [
                c.case_id
                for c in cases
                if c.state == "BANK_REPORTED_RESOLVED_PENDING_VERIFICATION"
            ],
            "messages": len(self._messages),
        }
