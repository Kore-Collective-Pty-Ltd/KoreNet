"""KoreCollect domain — event-sourced collections & dunning, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``CollectionCase`` — an overdue receivable under collection. Lifecycle
    OPEN -> IN_DUNNING (escalates through dunning stages) with terminal states
    RESOLVED (fully paid) or WRITTEN_OFF. ``record_payment`` reduces the
    outstanding balance and auto-RESOLVES on zero. Write-off is PROPOSE-only
    and gated. ``aging`` is read-only.

  * ``PaymentPlan`` — an instalment arrangement against a case. Lifecycle
    DRAFT -> ACTIVE -> COMPLETED / DEFAULTED. The schedule is built with exact
    instalment math (remainder on the final instalment). Recording instalments
    is internal tracking, not money movement.

  * ``DunningNotice`` — a dunning communication. Lifecycle DRAFT -> APPROVED ->
    DISPATCH_PROPOSED (gated) -> SENT. Dispatch is NEVER performed here.

Money is exact ``Money``; aging/scheduling is exact-decimal. Invalid transitions
RAISE (``CollectError``). Nothing moves value; write-off and notice dispatch are
proposed and gated.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

from aging import (
    STAGE_NONE,
    aging_bucket,
    dunning_stage,
    installment_schedule,
    next_dunning_stage,
)
from money import Money

__all__ = [
    "CollectError",
    "CaseState",
    "PlanState",
    "NoticeState",
    "DomainEvent",
    "CaseOpened",
    "DunningEscalated",
    "PaymentRecorded",
    "WriteoffProposed",
    "CaseWrittenOff",
    "PlanCreated",
    "PlanActivated",
    "InstallmentRecorded",
    "PlanCompleted",
    "PlanDefaulted",
    "NoticeDrafted",
    "NoticeApproved",
    "DispatchProposed",
    "NoticeSent",
    "CollectionCase",
    "PaymentPlan",
    "DunningNotice",
]

SOURCE = "korecollect"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CollectError(Exception):
    """Raised on any invalid collections-domain transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class CaseState(str, enum.Enum):
    OPEN = "open"
    IN_DUNNING = "in_dunning"
    WRITEOFF_PROPOSED = "writeoff_proposed"  # gated
    WRITTEN_OFF = "written_off"
    RESOLVED = "resolved"


class PlanState(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    COMPLETED = "completed"
    DEFAULTED = "defaulted"


class NoticeState(str, enum.Enum):
    DRAFT = "draft"
    APPROVED = "approved"
    DISPATCH_PROPOSED = "dispatch_proposed"  # gated
    SENT = "sent"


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
        return f"korenet.collect.{snake}.v1"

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


# -- CollectionCase events


@dataclass(frozen=True)
class CaseOpened(DomainEvent):
    debtor: str = ""
    currency: str = ""
    original_amount: Dict[str, Any] = field(default_factory=dict)
    days_past_due: int = 0
    bucket: str = ""
    stage: str = ""


@dataclass(frozen=True)
class DunningEscalated(DomainEvent):
    from_stage: str = ""
    to_stage: str = ""


@dataclass(frozen=True)
class PaymentRecorded(DomainEvent):
    amount: Dict[str, Any] = field(default_factory=dict)
    outstanding: Dict[str, Any] = field(default_factory=dict)
    reference: str = ""


@dataclass(frozen=True)
class WriteoffProposed(DomainEvent):
    runbook_id: str = ""
    outstanding: Dict[str, Any] = field(default_factory=dict)
    reason: str = ""


@dataclass(frozen=True)
class CaseWrittenOff(DomainEvent):
    reference: str = ""


# -- PaymentPlan events


@dataclass(frozen=True)
class PlanCreated(DomainEvent):
    case_id: str = ""
    currency: str = ""
    principal: Dict[str, Any] = field(default_factory=dict)
    installment_count: int = 0
    schedule: List[Dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class PlanActivated(DomainEvent):
    pass


@dataclass(frozen=True)
class InstallmentRecorded(DomainEvent):
    amount: Dict[str, Any] = field(default_factory=dict)
    index: int = 0
    paid_count: int = 0
    remaining: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PlanCompleted(DomainEvent):
    pass


@dataclass(frozen=True)
class PlanDefaulted(DomainEvent):
    reason: str = ""


# -- DunningNotice events


@dataclass(frozen=True)
class NoticeDrafted(DomainEvent):
    case_id: str = ""
    stage: str = ""
    amount_due: Dict[str, Any] = field(default_factory=dict)
    channel: str = ""


@dataclass(frozen=True)
class NoticeApproved(DomainEvent):
    approver: str = ""


@dataclass(frozen=True)
class DispatchProposed(DomainEvent):
    runbook_id: str = ""


@dataclass(frozen=True)
class NoticeSent(DomainEvent):
    reference: str = ""


# --------------------------------------------------------------------------- CollectionCase


@dataclass
class CollectionCase:
    aggregate_id: str
    state: CaseState = CaseState.OPEN
    debtor: str = ""
    currency: str = ""
    original_amount: Optional[Money] = None
    outstanding: Optional[Money] = None
    days_past_due: int = 0
    stage: str = STAGE_NONE
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        debtor: str,
        currency: str,
        amount: Money,
        days_past_due: int,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[CollectionCase, CaseOpened]":
        if not debtor:
            raise CollectError("debtor is required")
        if not isinstance(amount, Money) or not amount.is_positive:
            raise CollectError("amount must be a positive Money")
        if amount.currency != currency.upper():
            raise CollectError("amount currency must match case currency")
        if not isinstance(days_past_due, int) or days_past_due < 0:
            raise CollectError("days_past_due must be a non-negative int")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = CaseOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            debtor=debtor,
            currency=currency.upper(),
            original_amount=amount.to_dict(),
            days_past_due=days_past_due,
            bucket=aging_bucket(days_past_due),
            stage=dunning_stage(days_past_due),
        )
        c = cls(aggregate_id=agg_id)
        c.apply(evt)
        return c, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "CollectionCase":
        c = cls(aggregate_id=aggregate_id)
        for e in events:
            c.apply(e)
        return c

    def escalate(self, *, correlation_id: str) -> DunningEscalated:
        if self.state not in (CaseState.OPEN, CaseState.IN_DUNNING):
            raise CollectError("only an open/in-dunning case can escalate")
        to_stage = next_dunning_stage(
            self.stage if self.stage != STAGE_NONE else STAGE_NONE
        )
        if to_stage == self.stage:
            raise CollectError("case is already at the final dunning stage")
        evt = DunningEscalated(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            from_stage=self.stage,
            to_stage=to_stage,
        )
        self.apply(evt)
        return evt

    def record_payment(
        self, *, amount: Money, reference: str = "", correlation_id: str
    ) -> PaymentRecorded:
        if self.state not in (CaseState.OPEN, CaseState.IN_DUNNING):
            raise CollectError("only an open/in-dunning case can receive a payment")
        if not isinstance(amount, Money) or amount.currency != self.currency:
            raise CollectError("amount currency must match case currency")
        if not amount.is_positive:
            raise CollectError("payment amount must be strictly positive")
        if amount > self.outstanding:  # type: ignore[operator]
            raise CollectError("payment exceeds the outstanding balance")
        new_out = self.outstanding.subtract(amount)  # type: ignore[union-attr]
        evt = PaymentRecorded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            amount=amount.to_dict(),
            outstanding=new_out.to_dict(),
            reference=reference,
        )
        self.apply(evt)
        return evt

    def propose_writeoff(
        self, *, runbook_id: str, reason: str = "", correlation_id: str
    ) -> WriteoffProposed:
        """Open/in-dunning case -> PROPOSE write-off. Never writes off here."""
        if self.state not in (CaseState.OPEN, CaseState.IN_DUNNING):
            raise CollectError("only an open/in-dunning case can propose write-off")
        if self.outstanding is None or self.outstanding.is_zero:
            raise CollectError("nothing outstanding to write off")
        evt = WriteoffProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            outstanding=self.outstanding.to_dict(),
            reason=reason,
        )
        self.apply(evt)
        return evt

    def write_off(self, *, reference: str, correlation_id: str) -> CaseWrittenOff:
        if self.state != CaseState.WRITEOFF_PROPOSED:
            raise CollectError("only a writeoff-proposed case can be written off")
        if not reference:
            raise CollectError("reference is required")
        evt = CaseWrittenOff(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            reference=reference,
        )
        self.apply(evt)
        return evt

    def aging(self) -> Dict[str, Any]:
        return {
            "daysPastDue": self.days_past_due,
            "bucket": aging_bucket(self.days_past_due),
            "stage": self.stage,
            "outstanding": self.outstanding.to_dict(),  # type: ignore[union-attr]
        }

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CollectError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_CaseOpened(self, e: CaseOpened) -> None:
        self.state = CaseState.OPEN
        self.debtor = e.debtor
        self.currency = e.currency
        self.original_amount = Money.from_dict(e.original_amount)
        self.outstanding = Money.from_dict(e.original_amount)
        self.days_past_due = e.days_past_due
        self.stage = e.stage

    def _apply_DunningEscalated(self, e: DunningEscalated) -> None:
        self.state = CaseState.IN_DUNNING
        self.stage = e.to_stage

    def _apply_PaymentRecorded(self, e: PaymentRecorded) -> None:
        self.outstanding = Money.from_dict(e.outstanding)
        if self.outstanding.is_zero:
            self.state = CaseState.RESOLVED

    def _apply_WriteoffProposed(self, e: WriteoffProposed) -> None:
        self.state = CaseState.WRITEOFF_PROPOSED

    def _apply_CaseWrittenOff(self, e: CaseWrittenOff) -> None:
        self.state = CaseState.WRITTEN_OFF

    def snapshot(self) -> Dict[str, Any]:
        return {
            "caseId": self.aggregate_id,
            "state": self.state.value,
            "debtor": self.debtor,
            "currency": self.currency,
            "originalAmount": (
                self.original_amount.to_dict() if self.original_amount else None
            ),
            "outstanding": self.outstanding.to_dict() if self.outstanding else None,
            "daysPastDue": self.days_past_due,
            "bucket": aging_bucket(self.days_past_due),
            "stage": self.stage,
            "version": self.version,
        }


# --------------------------------------------------------------------------- PaymentPlan


@dataclass
class PaymentPlan:
    aggregate_id: str
    state: PlanState = PlanState.DRAFT
    case_id: str = ""
    currency: str = ""
    principal: Optional[Money] = None
    schedule: List[Money] = field(default_factory=list)
    paid_count: int = 0
    remaining: Optional[Money] = None
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        case_id: str,
        principal: Money,
        installment_count: int,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[PaymentPlan, PlanCreated]":
        if not case_id:
            raise CollectError("case_id is required")
        try:
            schedule = installment_schedule(principal, installment_count)
        except Exception as exc:
            raise CollectError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = PlanCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            case_id=case_id,
            currency=principal.currency,
            principal=principal.to_dict(),
            installment_count=installment_count,
            schedule=[m.to_dict() for m in schedule],
        )
        p = cls(aggregate_id=agg_id)
        p.apply(evt)
        return p, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "PaymentPlan":
        p = cls(aggregate_id=aggregate_id)
        for e in events:
            p.apply(e)
        return p

    def activate(self, *, correlation_id: str) -> PlanActivated:
        if self.state != PlanState.DRAFT:
            raise CollectError("only a DRAFT plan can be activated")
        evt = PlanActivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def record_installment(
        self, *, amount: Money, correlation_id: str
    ) -> List[DomainEvent]:
        """Record one scheduled instalment.

        Emits ``InstallmentRecorded`` and, when the final instalment lands,
        an additional ``PlanCompleted``. Returns EVERY emitted event so the
        caller persists them all (event-sourced: a lost completion event would
        drift the aggregate version and hide the terminal state).
        """
        if self.state != PlanState.ACTIVE:
            raise CollectError("only an ACTIVE plan can record instalments")
        if self.paid_count >= len(self.schedule):
            raise CollectError("all instalments already recorded")
        expected = self.schedule[self.paid_count]
        if amount != expected:
            raise CollectError(f"instalment amount {amount} != scheduled {expected}")
        new_remaining = self.remaining.subtract(amount)  # type: ignore[union-attr]
        evt = InstallmentRecorded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            amount=amount.to_dict(),
            index=self.paid_count,
            paid_count=self.paid_count + 1,
            remaining=new_remaining.to_dict(),
        )
        self.apply(evt)
        emitted: List[DomainEvent] = [evt]
        if self.paid_count >= len(self.schedule):
            done = PlanCompleted(
                aggregate_id=self.aggregate_id, correlation_id=correlation_id
            )
            self.apply(done)
            emitted.append(done)
        return emitted

    def mark_default(self, *, reason: str = "", correlation_id: str) -> PlanDefaulted:
        if self.state != PlanState.ACTIVE:
            raise CollectError("only an ACTIVE plan can default")
        evt = PlanDefaulted(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CollectError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_PlanCreated(self, e: PlanCreated) -> None:
        self.state = PlanState.DRAFT
        self.case_id = e.case_id
        self.currency = e.currency
        self.principal = Money.from_dict(e.principal)
        self.schedule = [Money.from_dict(m) for m in e.schedule]
        self.paid_count = 0
        self.remaining = Money.from_dict(e.principal)

    def _apply_PlanActivated(self, e: PlanActivated) -> None:
        self.state = PlanState.ACTIVE

    def _apply_InstallmentRecorded(self, e: InstallmentRecorded) -> None:
        self.paid_count = e.paid_count
        self.remaining = Money.from_dict(e.remaining)

    def _apply_PlanCompleted(self, e: PlanCompleted) -> None:
        self.state = PlanState.COMPLETED

    def _apply_PlanDefaulted(self, e: PlanDefaulted) -> None:
        self.state = PlanState.DEFAULTED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "planId": self.aggregate_id,
            "state": self.state.value,
            "caseId": self.case_id,
            "currency": self.currency,
            "principal": self.principal.to_dict() if self.principal else None,
            "installmentCount": len(self.schedule),
            "schedule": [m.to_dict() for m in self.schedule],
            "paidCount": self.paid_count,
            "remaining": self.remaining.to_dict() if self.remaining else None,
            "version": self.version,
        }


# --------------------------------------------------------------------------- DunningNotice


@dataclass
class DunningNotice:
    aggregate_id: str
    state: NoticeState = NoticeState.DRAFT
    case_id: str = ""
    stage: str = ""
    currency: str = ""
    amount_due: Optional[Money] = None
    channel: str = ""
    approver: str = ""
    runbook_id: str = ""
    reference: str = ""
    version: int = 0

    @classmethod
    def draft(
        cls,
        *,
        case_id: str,
        stage: str,
        amount_due: Money,
        channel: str = "EMAIL",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[DunningNotice, NoticeDrafted]":
        if not case_id:
            raise CollectError("case_id is required")
        if not isinstance(amount_due, Money) or not amount_due.is_positive:
            raise CollectError("amount_due must be a positive Money")
        if channel not in ("EMAIL", "POST", "SMS"):
            raise CollectError("channel must be EMAIL, POST or SMS")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = NoticeDrafted(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            case_id=case_id,
            stage=stage,
            amount_due=amount_due.to_dict(),
            channel=channel,
        )
        n = cls(aggregate_id=agg_id)
        n.apply(evt)
        return n, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "DunningNotice":
        n = cls(aggregate_id=aggregate_id)
        for e in events:
            n.apply(e)
        return n

    def approve(self, *, approver: str, correlation_id: str) -> NoticeApproved:
        if self.state != NoticeState.DRAFT:
            raise CollectError("only a DRAFT notice can be approved")
        if not approver:
            raise CollectError("approver is required")
        evt = NoticeApproved(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            approver=approver,
        )
        self.apply(evt)
        return evt

    def propose_dispatch(
        self, *, runbook_id: str, correlation_id: str
    ) -> DispatchProposed:
        """Approved notice -> PROPOSE dispatch. Never sends here."""
        if self.state != NoticeState.APPROVED:
            raise CollectError("only an APPROVED notice can propose dispatch")
        evt = DispatchProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
        )
        self.apply(evt)
        return evt

    def mark_sent(self, *, reference: str, correlation_id: str) -> NoticeSent:
        if self.state != NoticeState.DISPATCH_PROPOSED:
            raise CollectError("only a dispatch-proposed notice can be marked sent")
        if not reference:
            raise CollectError("reference is required")
        evt = NoticeSent(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            reference=reference,
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CollectError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_NoticeDrafted(self, e: NoticeDrafted) -> None:
        self.state = NoticeState.DRAFT
        self.case_id = e.case_id
        self.stage = e.stage
        self.amount_due = Money.from_dict(e.amount_due)
        self.currency = self.amount_due.currency
        self.channel = e.channel

    def _apply_NoticeApproved(self, e: NoticeApproved) -> None:
        self.state = NoticeState.APPROVED
        self.approver = e.approver

    def _apply_DispatchProposed(self, e: DispatchProposed) -> None:
        self.state = NoticeState.DISPATCH_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_NoticeSent(self, e: NoticeSent) -> None:
        self.state = NoticeState.SENT
        self.reference = e.reference

    def snapshot(self) -> Dict[str, Any]:
        return {
            "noticeId": self.aggregate_id,
            "state": self.state.value,
            "caseId": self.case_id,
            "stage": self.stage,
            "currency": self.currency,
            "amountDue": self.amount_due.to_dict() if self.amount_due else None,
            "channel": self.channel,
            "approver": self.approver,
            "runbookId": self.runbook_id,
            "reference": self.reference,
            "version": self.version,
        }


# --------------------------------------------------------------------------- helpers


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, Mapping):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj
