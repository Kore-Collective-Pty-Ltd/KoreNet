"""KoreLimit domain — event-sourced credit/exposure limit management, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``CreditLimit`` — a counterparty credit/exposure limit with a hard cap, a
    soft threshold (%), and running utilisation. Lifecycle ACTIVE <-> SUSPENDED,
    terminal CLOSED. ``draw`` evaluates the request against the projected
    exposure using the real limit engine and FAILS CLOSED on a hard breach when
    the limit is hard-enforced. ``repay`` reduces utilisation. ``classify`` is
    read-only.

  * ``LimitOverride`` — a gated request to permit a drawdown that would breach a
    hard cap. Lifecycle REQUESTED -> APPROVAL_PROPOSED (gated) -> APPROVED /
    REJECTED. The override is NEVER auto-approved; it stops at APPROVAL_PROPOSED.

  * ``BreachEvent`` — a recorded limit breach. Lifecycle OPEN -> ACKNOWLEDGED ->
    REMEDIATION_PROPOSED (gated) -> RESOLVED. Remediation is NEVER executed here.

Money is exact ``Money``; exposure math is exact-decimal. Invalid transitions
RAISE (``LimitDomainError``). Nothing moves value; every override / remediation
is proposed and gated.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from limits import (
    DECLINE,
    LimitError,
    classify_exposure,
    evaluate_drawdown,
    utilization_pct,
)
from money import Money

__all__ = [
    "LimitDomainError",
    "LimitState",
    "OverrideState",
    "BreachState",
    "DomainEvent",
    "LimitCreated",
    "LimitAdjusted",
    "LimitDrawn",
    "LimitRepaid",
    "LimitSuspended",
    "LimitReactivated",
    "LimitClosed",
    "OverrideRequested",
    "OverrideApprovalProposed",
    "OverrideApproved",
    "OverrideRejected",
    "BreachOpened",
    "BreachAcknowledged",
    "RemediationProposed",
    "BreachResolved",
    "CreditLimit",
    "LimitOverride",
    "BreachEvent",
]

SOURCE = "korelimit"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class LimitDomainError(Exception):
    """Raised on any invalid limit-domain transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class LimitState(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"


class OverrideState(str, enum.Enum):
    REQUESTED = "requested"
    APPROVAL_PROPOSED = "approval_proposed"  # gated
    APPROVED = "approved"
    REJECTED = "rejected"


class BreachState(str, enum.Enum):
    OPEN = "open"
    ACKNOWLEDGED = "acknowledged"
    REMEDIATION_PROPOSED = "remediation_proposed"  # gated
    RESOLVED = "resolved"


# --------------------------------------------------------------------------- events


@dataclass(frozen=True)
class DomainEvent:
    aggregate_id: str
    correlation_id: str
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def event_type(self) -> str:
        name = type(self).__name__
        snake = "".join(("_" + c.lower()) if c.isupper() else c for c in name).lstrip(
            "_"
        )
        return f"korenet.limit.{snake}.v1"

    def envelope(self) -> Dict[str, Any]:
        payload = {
            k: v
            for k, v in self.__dict__.items()
            if k not in {"aggregate_id", "correlation_id", "event_id", "occurred_at"}
        }
        return {
            "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
            "eventId": self.event_id,
            "eventType": self.event_type,
            "aggregateId": self.aggregate_id,
            "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at.isoformat(),
            "source": SOURCE,
            "payload": _jsonable(payload),
        }


# -- CreditLimit events


@dataclass(frozen=True)
class LimitCreated(DomainEvent):
    counterparty: str = ""
    currency: str = ""
    limit: Dict[str, Any] = field(default_factory=dict)
    soft_pct: str = "80"
    hard_enforced: bool = True


@dataclass(frozen=True)
class LimitAdjusted(DomainEvent):
    limit: Dict[str, Any] = field(default_factory=dict)
    reason: str = ""


@dataclass(frozen=True)
class LimitDrawn(DomainEvent):
    amount: Dict[str, Any] = field(default_factory=dict)
    used: Dict[str, Any] = field(default_factory=dict)
    decision: str = ""
    status: str = ""
    reference: str = ""


@dataclass(frozen=True)
class LimitRepaid(DomainEvent):
    amount: Dict[str, Any] = field(default_factory=dict)
    used: Dict[str, Any] = field(default_factory=dict)
    reference: str = ""


@dataclass(frozen=True)
class LimitSuspended(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class LimitReactivated(DomainEvent):
    pass


@dataclass(frozen=True)
class LimitClosed(DomainEvent):
    reason: str = ""


# -- LimitOverride events


@dataclass(frozen=True)
class OverrideRequested(DomainEvent):
    limit_id: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)
    reason: str = ""


@dataclass(frozen=True)
class OverrideApprovalProposed(DomainEvent):
    runbook_id: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class OverrideApproved(DomainEvent):
    approver: str = ""


@dataclass(frozen=True)
class OverrideRejected(DomainEvent):
    reason: str = ""


# -- BreachEvent events


@dataclass(frozen=True)
class BreachOpened(DomainEvent):
    limit_id: str = ""
    breach_type: str = ""
    exposure: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BreachAcknowledged(DomainEvent):
    acknowledged_by: str = ""


@dataclass(frozen=True)
class RemediationProposed(DomainEvent):
    runbook_id: str = ""


@dataclass(frozen=True)
class BreachResolved(DomainEvent):
    resolution_reference: str = ""


# --------------------------------------------------------------------------- CreditLimit


@dataclass
class CreditLimit:
    aggregate_id: str
    state: LimitState = LimitState.ACTIVE
    counterparty: str = ""
    currency: str = ""
    limit: Optional[Money] = None
    soft_pct: str = "80"
    hard_enforced: bool = True
    used: Optional[Money] = None
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        counterparty: str,
        currency: str,
        limit: Money,
        soft_pct: str = "80",
        hard_enforced: bool = True,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[CreditLimit, LimitCreated]":
        if not counterparty:
            raise LimitDomainError("counterparty is required")
        if not isinstance(limit, Money) or not limit.is_positive:
            raise LimitDomainError("limit must be a positive Money")
        if limit.currency != currency.upper():
            raise LimitDomainError("limit currency must match limit currency")
        _validate_pct(soft_pct)
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = LimitCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            counterparty=counterparty,
            currency=currency.upper(),
            limit=limit.to_dict(),
            soft_pct=str(soft_pct),
            hard_enforced=hard_enforced,
        )
        cl = cls(aggregate_id=agg_id)
        cl.apply(evt)
        return cl, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "CreditLimit":
        cl = cls(aggregate_id=aggregate_id)
        for e in events:
            cl.apply(e)
        return cl

    def adjust_limit(
        self, *, limit: Money, reason: str = "", correlation_id: str
    ) -> LimitAdjusted:
        if self.state != LimitState.ACTIVE:
            raise LimitDomainError("only an ACTIVE limit can be adjusted")
        if not isinstance(limit, Money) or not limit.is_positive:
            raise LimitDomainError("limit must be a positive Money")
        if limit.currency != self.currency:
            raise LimitDomainError("limit currency must match")
        evt = LimitAdjusted(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            limit=limit.to_dict(),
            reason=reason,
        )
        self.apply(evt)
        return evt

    def draw(
        self, *, amount: Money, reference: str = "", correlation_id: str
    ) -> LimitDrawn:
        if self.state != LimitState.ACTIVE:
            raise LimitDomainError("only an ACTIVE limit can be drawn")
        if not isinstance(amount, Money) or amount.currency != self.currency:
            raise LimitDomainError("amount currency must match limit currency")
        if not amount.is_positive:
            raise LimitDomainError("draw amount must be strictly positive")
        try:
            result = evaluate_drawdown(
                self.used,  # type: ignore[arg-type]
                amount,
                self.limit,  # type: ignore[arg-type]
                Decimal(self.soft_pct),
                self.hard_enforced,
            )
        except LimitError as exc:
            raise LimitDomainError(str(exc)) from exc
        if result["decision"] == DECLINE:
            raise LimitDomainError(
                f"drawdown declined: projected {result['status']} exceeds "
                f"hard-enforced limit (request an override)"
            )
        new_used = self.used.add(amount)  # type: ignore[union-attr]
        evt = LimitDrawn(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            amount=amount.to_dict(),
            used=new_used.to_dict(),
            decision=result["decision"],
            status=result["status"],
            reference=reference,
        )
        self.apply(evt)
        return evt

    def repay(
        self, *, amount: Money, reference: str = "", correlation_id: str
    ) -> LimitRepaid:
        if self.state == LimitState.CLOSED:
            raise LimitDomainError("cannot repay a CLOSED limit")
        if not isinstance(amount, Money) or amount.currency != self.currency:
            raise LimitDomainError("amount currency must match limit currency")
        if not amount.is_positive:
            raise LimitDomainError("repay amount must be strictly positive")
        if amount > self.used:  # type: ignore[operator]
            raise LimitDomainError("repay amount exceeds outstanding utilisation")
        new_used = self.used.subtract(amount)  # type: ignore[union-attr]
        evt = LimitRepaid(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            amount=amount.to_dict(),
            used=new_used.to_dict(),
            reference=reference,
        )
        self.apply(evt)
        return evt

    def suspend(self, *, reason: str, correlation_id: str) -> LimitSuspended:
        if self.state != LimitState.ACTIVE:
            raise LimitDomainError("only an ACTIVE limit can be suspended")
        evt = LimitSuspended(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def reactivate(self, *, correlation_id: str) -> LimitReactivated:
        if self.state != LimitState.SUSPENDED:
            raise LimitDomainError("only a SUSPENDED limit can be reactivated")
        evt = LimitReactivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def close(self, *, reason: str = "", correlation_id: str) -> LimitClosed:
        if self.state == LimitState.CLOSED:
            raise LimitDomainError("limit is already closed")
        if self.used is None or not self.used.is_zero:
            raise LimitDomainError("cannot close a limit with outstanding utilisation")
        evt = LimitClosed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def classify(self) -> Dict[str, Any]:
        status = classify_exposure(
            self.used, self.limit, Decimal(self.soft_pct)  # type: ignore[arg-type]
        )
        return {
            "status": status,
            "utilizationPct": str(
                utilization_pct(self.used, self.limit)  # type: ignore[arg-type]
            ),
            "used": self.used.to_dict(),  # type: ignore[union-attr]
            "limit": self.limit.to_dict(),  # type: ignore[union-attr]
        }

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise LimitDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_LimitCreated(self, e: LimitCreated) -> None:
        self.state = LimitState.ACTIVE
        self.counterparty = e.counterparty
        self.currency = e.currency
        self.limit = Money.from_dict(e.limit)
        self.soft_pct = e.soft_pct
        self.hard_enforced = e.hard_enforced
        self.used = Money.zero(e.currency)

    def _apply_LimitAdjusted(self, e: LimitAdjusted) -> None:
        self.limit = Money.from_dict(e.limit)

    def _apply_LimitDrawn(self, e: LimitDrawn) -> None:
        self.used = Money.from_dict(e.used)

    def _apply_LimitRepaid(self, e: LimitRepaid) -> None:
        self.used = Money.from_dict(e.used)

    def _apply_LimitSuspended(self, e: LimitSuspended) -> None:
        self.state = LimitState.SUSPENDED

    def _apply_LimitReactivated(self, e: LimitReactivated) -> None:
        self.state = LimitState.ACTIVE

    def _apply_LimitClosed(self, e: LimitClosed) -> None:
        self.state = LimitState.CLOSED

    def snapshot(self) -> Dict[str, Any]:
        snap = {
            "limitId": self.aggregate_id,
            "state": self.state.value,
            "counterparty": self.counterparty,
            "currency": self.currency,
            "limit": self.limit.to_dict() if self.limit else None,
            "softPct": self.soft_pct,
            "hardEnforced": self.hard_enforced,
            "used": self.used.to_dict() if self.used else None,
            "version": self.version,
        }
        if self.limit is not None and self.used is not None:
            snap["status"] = classify_exposure(
                self.used, self.limit, Decimal(self.soft_pct)
            )
            snap["utilizationPct"] = str(utilization_pct(self.used, self.limit))
        return snap


# --------------------------------------------------------------------------- LimitOverride


@dataclass
class LimitOverride:
    aggregate_id: str
    state: OverrideState = OverrideState.REQUESTED
    limit_id: str = ""
    currency: str = ""
    amount: Optional[Money] = None
    reason: str = ""
    approver: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def request(
        cls,
        *,
        limit_id: str,
        amount: Money,
        reason: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[LimitOverride, OverrideRequested]":
        if not limit_id:
            raise LimitDomainError("limit_id is required")
        if not isinstance(amount, Money) or not amount.is_positive:
            raise LimitDomainError("amount must be a positive Money")
        if not reason:
            raise LimitDomainError("reason is required for an override")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = OverrideRequested(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            limit_id=limit_id,
            amount=amount.to_dict(),
            reason=reason,
        )
        o = cls(aggregate_id=agg_id)
        o.apply(evt)
        return o, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "LimitOverride":
        o = cls(aggregate_id=aggregate_id)
        for e in events:
            o.apply(e)
        return o

    def propose_approval(
        self, *, runbook_id: str, correlation_id: str
    ) -> OverrideApprovalProposed:
        """Requested override -> PROPOSE approval. Never auto-approves."""
        if self.state != OverrideState.REQUESTED:
            raise LimitDomainError(
                "approval can only be proposed for a REQUESTED override"
            )
        evt = OverrideApprovalProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            amount=self.amount.to_dict(),  # type: ignore[union-attr]
        )
        self.apply(evt)
        return evt

    def approve(self, *, approver: str, correlation_id: str) -> OverrideApproved:
        if self.state != OverrideState.APPROVAL_PROPOSED:
            raise LimitDomainError("only an approval-proposed override can be approved")
        if not approver:
            raise LimitDomainError("approver is required")
        evt = OverrideApproved(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            approver=approver,
        )
        self.apply(evt)
        return evt

    def reject(self, *, reason: str, correlation_id: str) -> OverrideRejected:
        if self.state in (OverrideState.APPROVED, OverrideState.REJECTED):
            raise LimitDomainError("override is already resolved")
        evt = OverrideRejected(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise LimitDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_OverrideRequested(self, e: OverrideRequested) -> None:
        self.state = OverrideState.REQUESTED
        self.limit_id = e.limit_id
        self.amount = Money.from_dict(e.amount)
        self.currency = self.amount.currency
        self.reason = e.reason

    def _apply_OverrideApprovalProposed(self, e: OverrideApprovalProposed) -> None:
        self.state = OverrideState.APPROVAL_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_OverrideApproved(self, e: OverrideApproved) -> None:
        self.state = OverrideState.APPROVED
        self.approver = e.approver

    def _apply_OverrideRejected(self, e: OverrideRejected) -> None:
        self.state = OverrideState.REJECTED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "overrideId": self.aggregate_id,
            "state": self.state.value,
            "limitId": self.limit_id,
            "currency": self.currency,
            "amount": self.amount.to_dict() if self.amount else None,
            "reason": self.reason,
            "approver": self.approver,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- BreachEvent


@dataclass
class BreachEvent:
    aggregate_id: str
    state: BreachState = BreachState.OPEN
    limit_id: str = ""
    breach_type: str = ""
    currency: str = ""
    exposure: Optional[Money] = None
    acknowledged_by: str = ""
    resolution_reference: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        limit_id: str,
        breach_type: str,
        exposure: Money,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[BreachEvent, BreachOpened]":
        if not limit_id:
            raise LimitDomainError("limit_id is required")
        if breach_type not in ("SOFT_BREACH", "HARD_BREACH"):
            raise LimitDomainError("breach_type must be SOFT_BREACH or HARD_BREACH")
        if not isinstance(exposure, Money):
            raise LimitDomainError("exposure must be Money")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = BreachOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            limit_id=limit_id,
            breach_type=breach_type,
            exposure=exposure.to_dict(),
        )
        b = cls(aggregate_id=agg_id)
        b.apply(evt)
        return b, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "BreachEvent":
        b = cls(aggregate_id=aggregate_id)
        for e in events:
            b.apply(e)
        return b

    def acknowledge(
        self, *, acknowledged_by: str, correlation_id: str
    ) -> BreachAcknowledged:
        if self.state != BreachState.OPEN:
            raise LimitDomainError("only an OPEN breach can be acknowledged")
        if not acknowledged_by:
            raise LimitDomainError("acknowledged_by is required")
        evt = BreachAcknowledged(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            acknowledged_by=acknowledged_by,
        )
        self.apply(evt)
        return evt

    def propose_remediation(
        self, *, runbook_id: str, correlation_id: str
    ) -> RemediationProposed:
        """Acknowledged breach -> PROPOSE remediation. Never executes here."""
        if self.state != BreachState.ACKNOWLEDGED:
            raise LimitDomainError(
                "remediation can only be proposed for an ACKNOWLEDGED breach"
            )
        evt = RemediationProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
        )
        self.apply(evt)
        return evt

    def resolve(
        self, *, resolution_reference: str, correlation_id: str
    ) -> BreachResolved:
        if self.state != BreachState.REMEDIATION_PROPOSED:
            raise LimitDomainError("only a remediation-proposed breach can be resolved")
        if not resolution_reference:
            raise LimitDomainError("resolution_reference is required")
        evt = BreachResolved(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            resolution_reference=resolution_reference,
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise LimitDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_BreachOpened(self, e: BreachOpened) -> None:
        self.state = BreachState.OPEN
        self.limit_id = e.limit_id
        self.breach_type = e.breach_type
        self.exposure = Money.from_dict(e.exposure)
        self.currency = self.exposure.currency

    def _apply_BreachAcknowledged(self, e: BreachAcknowledged) -> None:
        self.state = BreachState.ACKNOWLEDGED
        self.acknowledged_by = e.acknowledged_by

    def _apply_RemediationProposed(self, e: RemediationProposed) -> None:
        self.state = BreachState.REMEDIATION_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_BreachResolved(self, e: BreachResolved) -> None:
        self.state = BreachState.RESOLVED
        self.resolution_reference = e.resolution_reference

    def snapshot(self) -> Dict[str, Any]:
        return {
            "breachId": self.aggregate_id,
            "state": self.state.value,
            "limitId": self.limit_id,
            "breachType": self.breach_type,
            "currency": self.currency,
            "exposure": self.exposure.to_dict() if self.exposure else None,
            "acknowledgedBy": self.acknowledged_by,
            "resolutionReference": self.resolution_reference,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- helpers


def _validate_pct(soft_pct: str) -> None:
    try:
        p = Decimal(str(soft_pct))
    except Exception as exc:
        raise LimitDomainError(f"invalid soft_pct: {soft_pct!r}") from exc
    if p < 0 or p > 100:
        raise LimitDomainError("soft_pct must be within [0, 100]")


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, Mapping):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj
