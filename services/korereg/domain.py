"""KoreReg domain — event-sourced, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``TransactionReport`` — a MiFID II RTS-22-style transaction report. Lifecycle:
    DRAFT -> VALIDATED -> SUBMISSION_PROPOSED (gated) -> (ACKNOWLEDGED | REJECTED).
    Validation checks the buyer/seller/reporting LEIs with the real ISO 17442
    check. Submission to the regulator is NEVER executed here — a validated report
    reaches SUBMISSION_PROPOSED and STOPS; the actual filing is a gated runbook.

  * ``SuspiciousActivityReport`` — an AML SAR/STR. Lifecycle:
    OPENED -> UNDER_REVIEW -> (FILING_PROPOSED (gated) | DISMISSED) -> CLOSED. The
    filing to the FIU is proposed only.

  * ``ReportingObligation`` — a recurring regulatory obligation with a frequency
    and a reporting lag. Lifecycle ACTIVE <-> SUSPENDED. Recording a period end
    computes the submission deadline (``identifiers.reporting_due_date``).

Money is exact ``Money``. Invalid transitions RAISE (``RegError``). Nothing files
or submits to a regulator; every regulator-facing action is proposed and gated.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Mapping, Optional, Tuple

from identifiers import LeiError, reporting_due_date, validate_lei
from money import Money

__all__ = [
    "RegError",
    "ReportState",
    "SarState",
    "ObligationState",
    "Frequency",
    "DomainEvent",
    "ReportDrafted",
    "ReportValidated",
    "ReportSubmissionProposed",
    "ReportAcknowledged",
    "ReportRejected",
    "SarOpened",
    "SarUnderReview",
    "SarFilingProposed",
    "SarDismissed",
    "SarClosed",
    "ObligationRegistered",
    "PeriodEndRecorded",
    "ObligationSuspended",
    "ObligationReactivated",
    "TransactionReport",
    "SuspiciousActivityReport",
    "ReportingObligation",
]

SOURCE = "korereg"

_FREQUENCIES = {"daily", "weekly", "monthly", "quarterly", "annual"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RegError(Exception):
    """Raised on any invalid regulatory-reporting transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class ReportState(str, enum.Enum):
    DRAFT = "draft"
    VALIDATED = "validated"
    SUBMISSION_PROPOSED = "submission_proposed"  # gated
    ACKNOWLEDGED = "acknowledged"
    REJECTED = "rejected"


class SarState(str, enum.Enum):
    OPENED = "opened"
    UNDER_REVIEW = "under_review"
    FILING_PROPOSED = "filing_proposed"  # gated
    DISMISSED = "dismissed"
    CLOSED = "closed"


class ObligationState(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class Frequency(str, enum.Enum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    QUARTERLY = "quarterly"
    ANNUAL = "annual"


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
        return f"korenet.reg.{snake}.v1"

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


# -- TransactionReport events


@dataclass(frozen=True)
class ReportDrafted(DomainEvent):
    reporting_entity_lei: str = ""
    buyer_lei: str = ""
    seller_lei: str = ""
    instrument_id: str = ""
    quantity: str = "0"
    price: Dict[str, Any] = field(default_factory=dict)
    trade_datetime: str = ""
    venue: str = ""


@dataclass(frozen=True)
class ReportValidated(DomainEvent):
    pass


@dataclass(frozen=True)
class ReportSubmissionProposed(DomainEvent):
    runbook_id: str = ""
    regime: str = ""


@dataclass(frozen=True)
class ReportAcknowledged(DomainEvent):
    regulator_reference: str = ""


@dataclass(frozen=True)
class ReportRejected(DomainEvent):
    reason: str = ""


# -- SAR events


@dataclass(frozen=True)
class SarOpened(DomainEvent):
    subject: str = ""
    activity_type: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)
    narrative: str = ""


@dataclass(frozen=True)
class SarUnderReview(DomainEvent):
    pass


@dataclass(frozen=True)
class SarFilingProposed(DomainEvent):
    runbook_id: str = ""
    fiu: str = ""


@dataclass(frozen=True)
class SarDismissed(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class SarClosed(DomainEvent):
    reason: str = ""


# -- ReportingObligation events


@dataclass(frozen=True)
class ObligationRegistered(DomainEvent):
    name: str = ""
    frequency: str = ""
    jurisdiction: str = ""
    lag_business_days: int = 0


@dataclass(frozen=True)
class PeriodEndRecorded(DomainEvent):
    period_end: str = ""
    due_date: str = ""


@dataclass(frozen=True)
class ObligationSuspended(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class ObligationReactivated(DomainEvent):
    pass


# --------------------------------------------------------------------------- TransactionReport


@dataclass
class TransactionReport:
    aggregate_id: str
    state: ReportState = ReportState.DRAFT
    reporting_entity_lei: str = ""
    buyer_lei: str = ""
    seller_lei: str = ""
    instrument_id: str = ""
    quantity: Optional[Decimal] = None
    price: Optional[Money] = None
    trade_datetime: str = ""
    venue: str = ""
    regulator_reference: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def draft(
        cls,
        *,
        reporting_entity_lei: str,
        buyer_lei: str,
        seller_lei: str,
        instrument_id: str,
        quantity: "str | Decimal",
        price: Money,
        trade_datetime: str,
        venue: str = "",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[TransactionReport, ReportDrafted]":
        try:
            re_lei = validate_lei(reporting_entity_lei)
            b_lei = validate_lei(buyer_lei)
            s_lei = validate_lei(seller_lei)
        except LeiError as exc:
            raise RegError(str(exc)) from exc
        if not instrument_id:
            raise RegError("instrument_id is required")
        qty = _parse_quantity(quantity)
        if not isinstance(price, Money) or not price.is_positive:
            raise RegError("price must be a positive Money")
        if not trade_datetime:
            raise RegError("trade_datetime is required")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = ReportDrafted(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            reporting_entity_lei=re_lei,
            buyer_lei=b_lei,
            seller_lei=s_lei,
            instrument_id=instrument_id,
            quantity=str(qty),
            price=price.to_dict(),
            trade_datetime=trade_datetime,
            venue=venue,
        )
        rep = cls(aggregate_id=agg_id)
        rep.apply(evt)
        return rep, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "TransactionReport":
        rep = cls(aggregate_id=aggregate_id)
        for e in events:
            rep.apply(e)
        return rep

    def validate(self, *, correlation_id: str) -> ReportValidated:
        if self.state != ReportState.DRAFT:
            raise RegError(
                f"can only validate a DRAFT report (state={self.state.value})"
            )
        # Re-run the real LEI checks defensively before marking valid.
        for lei in (self.reporting_entity_lei, self.buyer_lei, self.seller_lei):
            try:
                validate_lei(lei)
            except LeiError as exc:
                raise RegError(str(exc)) from exc
        evt = ReportValidated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def propose_submission(
        self, *, runbook_id: str, regime: str = "MiFIR", correlation_id: str
    ) -> ReportSubmissionProposed:
        """Validated report -> PROPOSE submission. Never submits to the regulator."""
        if self.state != ReportState.VALIDATED:
            raise RegError("submission can only be proposed for a VALIDATED report")
        evt = ReportSubmissionProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            regime=regime,
        )
        self.apply(evt)
        return evt

    def acknowledge(
        self, *, regulator_reference: str, correlation_id: str
    ) -> ReportAcknowledged:
        if self.state != ReportState.SUBMISSION_PROPOSED:
            raise RegError("only a submitted (proposed) report can be acknowledged")
        evt = ReportAcknowledged(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            regulator_reference=regulator_reference,
        )
        self.apply(evt)
        return evt

    def reject(self, *, reason: str, correlation_id: str) -> ReportRejected:
        if self.state not in (ReportState.DRAFT, ReportState.SUBMISSION_PROPOSED):
            raise RegError("report cannot be rejected from its current state")
        evt = ReportRejected(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise RegError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_ReportDrafted(self, e: ReportDrafted) -> None:
        self.state = ReportState.DRAFT
        self.reporting_entity_lei = e.reporting_entity_lei
        self.buyer_lei = e.buyer_lei
        self.seller_lei = e.seller_lei
        self.instrument_id = e.instrument_id
        self.quantity = Decimal(e.quantity)
        self.price = Money.from_dict(e.price)
        self.trade_datetime = e.trade_datetime
        self.venue = e.venue

    def _apply_ReportValidated(self, e: ReportValidated) -> None:
        self.state = ReportState.VALIDATED

    def _apply_ReportSubmissionProposed(self, e: ReportSubmissionProposed) -> None:
        self.state = ReportState.SUBMISSION_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_ReportAcknowledged(self, e: ReportAcknowledged) -> None:
        self.state = ReportState.ACKNOWLEDGED
        self.regulator_reference = e.regulator_reference

    def _apply_ReportRejected(self, e: ReportRejected) -> None:
        self.state = ReportState.REJECTED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "reportId": self.aggregate_id,
            "state": self.state.value,
            "reportingEntityLei": self.reporting_entity_lei,
            "buyerLei": self.buyer_lei,
            "sellerLei": self.seller_lei,
            "instrumentId": self.instrument_id,
            "quantity": str(self.quantity) if self.quantity is not None else None,
            "price": self.price.to_dict() if self.price else None,
            "tradeDatetime": self.trade_datetime,
            "venue": self.venue,
            "regulatorReference": self.regulator_reference,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- SAR


@dataclass
class SuspiciousActivityReport:
    aggregate_id: str
    state: SarState = SarState.OPENED
    subject: str = ""
    activity_type: str = ""
    amount: Optional[Money] = None
    narrative: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        subject: str,
        activity_type: str,
        amount: Money,
        narrative: str = "",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[SuspiciousActivityReport, SarOpened]":
        if not subject:
            raise RegError("subject is required")
        if not activity_type:
            raise RegError("activity_type is required")
        if not isinstance(amount, Money) or not amount.is_positive:
            raise RegError("amount must be a positive Money")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = SarOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            subject=subject,
            activity_type=activity_type,
            amount=amount.to_dict(),
            narrative=narrative,
        )
        sar = cls(aggregate_id=agg_id)
        sar.apply(evt)
        return sar, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "SuspiciousActivityReport":
        sar = cls(aggregate_id=aggregate_id)
        for e in events:
            sar.apply(e)
        return sar

    def review(self, *, correlation_id: str) -> SarUnderReview:
        if self.state != SarState.OPENED:
            raise RegError(f"can only review an OPENED SAR (state={self.state.value})")
        evt = SarUnderReview(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def propose_filing(
        self, *, runbook_id: str, fiu: str = "", correlation_id: str
    ) -> SarFilingProposed:
        """Reviewed SAR -> PROPOSE filing to the FIU. Never files here."""
        if self.state != SarState.UNDER_REVIEW:
            raise RegError("filing can only be proposed for a SAR UNDER_REVIEW")
        evt = SarFilingProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            fiu=fiu,
        )
        self.apply(evt)
        return evt

    def dismiss(self, *, reason: str, correlation_id: str) -> SarDismissed:
        if self.state not in (SarState.OPENED, SarState.UNDER_REVIEW):
            raise RegError("only an OPENED or UNDER_REVIEW SAR can be dismissed")
        evt = SarDismissed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def close(self, *, reason: str, correlation_id: str) -> SarClosed:
        if self.state not in (SarState.FILING_PROPOSED, SarState.DISMISSED):
            raise RegError(
                "only a resolved SAR (filed-proposed/dismissed) can be closed"
            )
        evt = SarClosed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise RegError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_SarOpened(self, e: SarOpened) -> None:
        self.state = SarState.OPENED
        self.subject = e.subject
        self.activity_type = e.activity_type
        self.amount = Money.from_dict(e.amount)
        self.narrative = e.narrative

    def _apply_SarUnderReview(self, e: SarUnderReview) -> None:
        self.state = SarState.UNDER_REVIEW

    def _apply_SarFilingProposed(self, e: SarFilingProposed) -> None:
        self.state = SarState.FILING_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_SarDismissed(self, e: SarDismissed) -> None:
        self.state = SarState.DISMISSED

    def _apply_SarClosed(self, e: SarClosed) -> None:
        self.state = SarState.CLOSED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "sarId": self.aggregate_id,
            "state": self.state.value,
            "subject": self.subject,
            "activityType": self.activity_type,
            "amount": self.amount.to_dict() if self.amount else None,
            "narrative": self.narrative,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- ReportingObligation


@dataclass
class ReportingObligation:
    aggregate_id: str
    state: ObligationState = ObligationState.ACTIVE
    name: str = ""
    frequency: Frequency = Frequency.MONTHLY
    jurisdiction: str = ""
    lag_business_days: int = 0
    last_period_end: Optional[date] = None
    last_due_date: Optional[date] = None
    version: int = 0

    @classmethod
    def register(
        cls,
        *,
        name: str,
        frequency: str,
        jurisdiction: str,
        lag_business_days: int,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[ReportingObligation, ObligationRegistered]":
        if not name:
            raise RegError("obligation name is required")
        freq = (frequency or "").lower()
        if freq not in _FREQUENCIES:
            raise RegError(
                f"unsupported frequency {frequency!r} "
                f"(one of {', '.join(sorted(_FREQUENCIES))})"
            )
        if not isinstance(lag_business_days, int) or lag_business_days < 0:
            raise RegError("lag_business_days must be a non-negative integer")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = ObligationRegistered(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            name=name,
            frequency=freq,
            jurisdiction=jurisdiction,
            lag_business_days=lag_business_days,
        )
        ob = cls(aggregate_id=agg_id)
        ob.apply(evt)
        return ob, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "ReportingObligation":
        ob = cls(aggregate_id=aggregate_id)
        for e in events:
            ob.apply(e)
        return ob

    def record_period_end(
        self, *, period_end: date, correlation_id: str
    ) -> PeriodEndRecorded:
        if self.state != ObligationState.ACTIVE:
            raise RegError("cannot record a period end on a suspended obligation")
        try:
            due = reporting_due_date(period_end, self.lag_business_days)
        except LeiError as exc:
            raise RegError(str(exc)) from exc
        evt = PeriodEndRecorded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            period_end=period_end.isoformat(),
            due_date=due.isoformat(),
        )
        self.apply(evt)
        return evt

    def suspend(self, *, reason: str, correlation_id: str) -> ObligationSuspended:
        if self.state != ObligationState.ACTIVE:
            raise RegError("obligation is not active")
        evt = ObligationSuspended(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def reactivate(self, *, correlation_id: str) -> ObligationReactivated:
        if self.state != ObligationState.SUSPENDED:
            raise RegError("obligation is not suspended")
        evt = ObligationReactivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise RegError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_ObligationRegistered(self, e: ObligationRegistered) -> None:
        self.state = ObligationState.ACTIVE
        self.name = e.name
        self.frequency = Frequency(e.frequency)
        self.jurisdiction = e.jurisdiction
        self.lag_business_days = e.lag_business_days

    def _apply_PeriodEndRecorded(self, e: PeriodEndRecorded) -> None:
        self.last_period_end = date.fromisoformat(e.period_end)
        self.last_due_date = date.fromisoformat(e.due_date)

    def _apply_ObligationSuspended(self, e: ObligationSuspended) -> None:
        self.state = ObligationState.SUSPENDED

    def _apply_ObligationReactivated(self, e: ObligationReactivated) -> None:
        self.state = ObligationState.ACTIVE

    def snapshot(self) -> Dict[str, Any]:
        return {
            "obligationId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "frequency": self.frequency.value,
            "jurisdiction": self.jurisdiction,
            "lagBusinessDays": self.lag_business_days,
            "lastPeriodEnd": (
                self.last_period_end.isoformat() if self.last_period_end else None
            ),
            "lastDueDate": (
                self.last_due_date.isoformat() if self.last_due_date else None
            ),
            "version": self.version,
        }


# --------------------------------------------------------------------------- helpers


def _parse_quantity(value: "str | int | Decimal") -> Decimal:
    if isinstance(value, float):
        raise RegError("quantity must not be a float (precision loss)")
    try:
        q = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise RegError(f"invalid quantity: {value!r}") from exc
    if q != q:  # NaN
        raise RegError("quantity is NaN")
    if q <= 0:
        raise RegError("quantity must be strictly positive")
    return q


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
