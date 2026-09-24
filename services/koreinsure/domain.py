"""KoreInsure domain — event-sourced, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``Policy`` — an insurance/surety policy. Lifecycle:
    QUOTED -> BOUND -> ACTIVE -> (EXPIRED | LAPSED | CANCELLED). The gross premium
    is computed at quote time by the real premium engine. Cancellation computes a
    pro-rata unearned-premium refund which is PROPOSED (gated) — the refund is
    never paid here.

  * ``Claim`` — a claim against a policy. Lifecycle:
    REPORTED -> UNDER_REVIEW -> (PAYOUT_PROPOSED (gated) | DENIED) -> CLOSED. The
    approved payout is PROPOSED only; the actual indemnity payment is a gated
    runbook action.

  * ``RatingTable`` — a published rating table of per-peril base rates.
    Lifecycle DRAFT -> PUBLISHED -> SUPERSEDED, with a rate lookup used by
    underwriting.

Money is exact ``Money``; rates/factors are exact ``Decimal``. Invalid
transitions RAISE (``InsureError``). Nothing executes premium refunds or claim
payouts.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple
from money import CURRENCY_MINOR_UNITS, Money
from premium import PremiumError, compute_premium, parse_rate, unearned_premium

__all__ = [
    "InsureError",
    "PolicyState",
    "ClaimState",
    "TableState",
    "Product",
    "DomainEvent",
    "PolicyQuoted",
    "PolicyBound",
    "PolicyActivated",
    "PolicyCancelled",
    "PolicyLapsed",
    "PolicyExpired",
    "ClaimReported",
    "ReserveSet",
    "ClaimUnderReview",
    "ClaimPayoutProposed",
    "ClaimDenied",
    "ClaimClosed",
    "RatingTableCreated",
    "RatingRateAdded",
    "RatingTablePublished",
    "RatingTableSuperseded",
    "Policy",
    "Claim",
    "RatingTable",
]

SOURCE = "koreinsure"

_PRODUCTS = {"property", "liability", "surety", "credit", "marine", "engineering"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class InsureError(Exception):
    """Raised on any invalid insurance transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class Product(str, enum.Enum):
    PROPERTY = "property"
    LIABILITY = "liability"
    SURETY = "surety"
    CREDIT = "credit"
    MARINE = "marine"
    ENGINEERING = "engineering"


class PolicyState(str, enum.Enum):
    QUOTED = "quoted"
    BOUND = "bound"
    ACTIVE = "active"
    EXPIRED = "expired"
    LAPSED = "lapsed"
    CANCELLED = "cancelled"


class ClaimState(str, enum.Enum):
    REPORTED = "reported"
    UNDER_REVIEW = "under_review"
    PAYOUT_PROPOSED = "payout_proposed"  # gated, terminal-ish (-> closed)
    DENIED = "denied"
    CLOSED = "closed"


class TableState(str, enum.Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    SUPERSEDED = "superseded"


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
        return f"korenet.insure.{snake}.v1"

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


# -- Policy events


@dataclass(frozen=True)
class PolicyQuoted(DomainEvent):
    insured: str = ""
    product: str = ""
    sum_insured: Dict[str, Any] = field(default_factory=dict)
    base_rate: str = "0"
    factors: List[str] = field(default_factory=list)
    premium: Dict[str, Any] = field(default_factory=dict)
    effective_date: str = ""
    expiry_date: str = ""


@dataclass(frozen=True)
class PolicyBound(DomainEvent):
    pass


@dataclass(frozen=True)
class PolicyActivated(DomainEvent):
    pass


@dataclass(frozen=True)
class PolicyCancelled(DomainEvent):
    reason: str = ""
    as_of: str = ""
    proposed_refund: Dict[str, Any] = field(default_factory=dict)
    runbook_id: str = ""


@dataclass(frozen=True)
class PolicyLapsed(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class PolicyExpired(DomainEvent):
    pass


# -- Claim events


@dataclass(frozen=True)
class ClaimReported(DomainEvent):
    policy_id: str = ""
    loss_amount: Dict[str, Any] = field(default_factory=dict)
    description: str = ""


@dataclass(frozen=True)
class ReserveSet(DomainEvent):
    reserve: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ClaimUnderReview(DomainEvent):
    pass


@dataclass(frozen=True)
class ClaimPayoutProposed(DomainEvent):
    approved_amount: Dict[str, Any] = field(default_factory=dict)
    runbook_id: str = ""


@dataclass(frozen=True)
class ClaimDenied(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class ClaimClosed(DomainEvent):
    reason: str = ""


# -- RatingTable events


@dataclass(frozen=True)
class RatingTableCreated(DomainEvent):
    name: str = ""
    product: str = ""


@dataclass(frozen=True)
class RatingRateAdded(DomainEvent):
    peril: str = ""
    base_rate: str = "0"


@dataclass(frozen=True)
class RatingTablePublished(DomainEvent):
    rate_count: int = 0


@dataclass(frozen=True)
class RatingTableSuperseded(DomainEvent):
    reason: str = ""


# --------------------------------------------------------------------------- Policy


@dataclass
class Policy:
    aggregate_id: str
    state: PolicyState = PolicyState.QUOTED
    insured: str = ""
    product: Product = Product.PROPERTY
    sum_insured: Optional[Money] = None
    base_rate: Optional[Decimal] = None
    factors: Tuple[str, ...] = ()
    premium: Optional[Money] = None
    effective_date: Optional[date] = None
    expiry_date: Optional[date] = None
    cancellation_refund: Optional[Money] = None
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def quote(
        cls,
        *,
        insured: str,
        product: str,
        sum_insured: Money,
        base_rate: "str | Decimal",
        effective_date: date,
        expiry_date: date,
        factors: Sequence["str | Decimal"] = (),
        minimum_premium: Optional[Money] = None,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[Policy, PolicyQuoted]":
        if not insured:
            raise InsureError("insured is required")
        try:
            prod = Product(product)
        except ValueError as exc:
            raise InsureError(
                f"unsupported product {product!r} "
                f"(one of {', '.join(sorted(_PRODUCTS))})"
            ) from exc
        if expiry_date <= effective_date:
            raise InsureError("expiry date must be after effective date")
        try:
            rate = parse_rate(base_rate)
            premium = compute_premium(
                sum_insured=sum_insured,
                base_rate=base_rate,
                factors=factors,
                minimum_premium=minimum_premium,
            )
        except PremiumError as exc:
            raise InsureError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = PolicyQuoted(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            insured=insured,
            product=prod.value,
            sum_insured=sum_insured.to_dict(),
            base_rate=str(rate),
            factors=[str(f) for f in factors],
            premium=premium.to_dict(),
            effective_date=effective_date.isoformat(),
            expiry_date=expiry_date.isoformat(),
        )
        pol = cls(aggregate_id=agg_id)
        pol.apply(evt)
        return pol, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Policy":
        pol = cls(aggregate_id=aggregate_id)
        for e in events:
            pol.apply(e)
        return pol

    def bind(self, *, correlation_id: str) -> PolicyBound:
        if self.state != PolicyState.QUOTED:
            raise InsureError(
                f"can only bind a QUOTED policy (state={self.state.value})"
            )
        evt = PolicyBound(aggregate_id=self.aggregate_id, correlation_id=correlation_id)
        self.apply(evt)
        return evt

    def activate(self, *, correlation_id: str) -> PolicyActivated:
        if self.state != PolicyState.BOUND:
            raise InsureError(
                f"can only activate a BOUND policy (state={self.state.value})"
            )
        evt = PolicyActivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def cancel(
        self, *, reason: str, as_of: date, runbook_id: str, correlation_id: str
    ) -> PolicyCancelled:
        """Cancel and PROPOSE a pro-rata unearned-premium refund. Never pays here."""
        if self.state not in (PolicyState.BOUND, PolicyState.ACTIVE):
            raise InsureError("only a BOUND or ACTIVE policy can be cancelled")
        try:
            refund = unearned_premium(
                premium=self.premium,
                effective=self.effective_date,
                expiry=self.expiry_date,
                as_of=as_of,
            )
        except PremiumError as exc:
            raise InsureError(str(exc)) from exc
        evt = PolicyCancelled(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            reason=reason,
            as_of=as_of.isoformat(),
            proposed_refund=refund.to_dict(),
            runbook_id=runbook_id,
        )
        self.apply(evt)
        return evt

    def lapse(self, *, reason: str, correlation_id: str) -> PolicyLapsed:
        if self.state != PolicyState.ACTIVE:
            raise InsureError("only an ACTIVE policy can lapse")
        evt = PolicyLapsed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def expire(self, *, correlation_id: str) -> PolicyExpired:
        if self.state != PolicyState.ACTIVE:
            raise InsureError("only an ACTIVE policy can expire")
        evt = PolicyExpired(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise InsureError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_PolicyQuoted(self, e: PolicyQuoted) -> None:
        self.state = PolicyState.QUOTED
        self.insured = e.insured
        self.product = Product(e.product)
        self.sum_insured = Money.from_dict(e.sum_insured)
        self.base_rate = Decimal(e.base_rate)
        self.factors = tuple(e.factors)
        self.premium = Money.from_dict(e.premium)
        self.effective_date = date.fromisoformat(e.effective_date)
        self.expiry_date = date.fromisoformat(e.expiry_date)

    def _apply_PolicyBound(self, e: PolicyBound) -> None:
        self.state = PolicyState.BOUND

    def _apply_PolicyActivated(self, e: PolicyActivated) -> None:
        self.state = PolicyState.ACTIVE

    def _apply_PolicyCancelled(self, e: PolicyCancelled) -> None:
        self.state = PolicyState.CANCELLED
        self.cancellation_refund = Money.from_dict(e.proposed_refund)
        self.runbook_id = e.runbook_id

    def _apply_PolicyLapsed(self, e: PolicyLapsed) -> None:
        self.state = PolicyState.LAPSED

    def _apply_PolicyExpired(self, e: PolicyExpired) -> None:
        self.state = PolicyState.EXPIRED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "policyId": self.aggregate_id,
            "state": self.state.value,
            "insured": self.insured,
            "product": self.product.value,
            "sumInsured": self.sum_insured.to_dict() if self.sum_insured else None,
            "baseRate": str(self.base_rate) if self.base_rate is not None else None,
            "factors": list(self.factors),
            "premium": self.premium.to_dict() if self.premium else None,
            "effectiveDate": (
                self.effective_date.isoformat() if self.effective_date else None
            ),
            "expiryDate": self.expiry_date.isoformat() if self.expiry_date else None,
            "cancellationRefund": (
                self.cancellation_refund.to_dict() if self.cancellation_refund else None
            ),
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- Claim


@dataclass
class Claim:
    aggregate_id: str
    state: ClaimState = ClaimState.REPORTED
    policy_id: str = ""
    loss_amount: Optional[Money] = None
    reserve: Optional[Money] = None
    approved_amount: Optional[Money] = None
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def report(
        cls,
        *,
        policy_id: str,
        loss_amount: Money,
        description: str = "",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[Claim, ClaimReported]":
        if not policy_id:
            raise InsureError("policy_id is required")
        if not isinstance(loss_amount, Money) or not loss_amount.is_positive:
            raise InsureError("loss_amount must be a positive Money")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = ClaimReported(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            policy_id=policy_id,
            loss_amount=loss_amount.to_dict(),
            description=description,
        )
        claim = cls(aggregate_id=agg_id)
        claim.apply(evt)
        return claim, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Claim":
        claim = cls(aggregate_id=aggregate_id)
        for e in events:
            claim.apply(e)
        return claim

    def set_reserve(self, *, reserve: Money, correlation_id: str) -> ReserveSet:
        if self.state in (
            ClaimState.DENIED,
            ClaimState.CLOSED,
            ClaimState.PAYOUT_PROPOSED,
        ):
            raise InsureError("cannot set a reserve on a resolved claim")
        if not isinstance(reserve, Money) or reserve.is_negative:
            raise InsureError("reserve must be a non-negative Money")
        if reserve.currency != self.loss_amount.currency:
            raise InsureError("reserve currency must match the loss currency")
        evt = ReserveSet(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            reserve=reserve.to_dict(),
        )
        self.apply(evt)
        return evt

    def review(self, *, correlation_id: str) -> ClaimUnderReview:
        if self.state != ClaimState.REPORTED:
            raise InsureError(
                f"can only review a REPORTED claim (state={self.state.value})"
            )
        evt = ClaimUnderReview(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def propose_payout(
        self, *, approved_amount: Money, runbook_id: str, correlation_id: str
    ) -> ClaimPayoutProposed:
        """Approve and PROPOSE a payout. Never pays the indemnity here."""
        if self.state != ClaimState.UNDER_REVIEW:
            raise InsureError("payout can only be proposed for a claim UNDER_REVIEW")
        if not isinstance(approved_amount, Money) or not approved_amount.is_positive:
            raise InsureError("approved_amount must be a positive Money")
        if approved_amount.currency != self.loss_amount.currency:
            raise InsureError("approved_amount currency must match the loss currency")
        if approved_amount > self.loss_amount:
            raise InsureError("approved_amount cannot exceed the reported loss")
        evt = ClaimPayoutProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            approved_amount=approved_amount.to_dict(),
            runbook_id=runbook_id,
        )
        self.apply(evt)
        return evt

    def deny(self, *, reason: str, correlation_id: str) -> ClaimDenied:
        if self.state not in (ClaimState.REPORTED, ClaimState.UNDER_REVIEW):
            raise InsureError("only a REPORTED or UNDER_REVIEW claim can be denied")
        evt = ClaimDenied(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def close(self, *, reason: str, correlation_id: str) -> ClaimClosed:
        if self.state not in (ClaimState.PAYOUT_PROPOSED, ClaimState.DENIED):
            raise InsureError(
                "only a resolved claim (paid-proposed/denied) can be closed"
            )
        evt = ClaimClosed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise InsureError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_ClaimReported(self, e: ClaimReported) -> None:
        self.state = ClaimState.REPORTED
        self.policy_id = e.policy_id
        self.loss_amount = Money.from_dict(e.loss_amount)

    def _apply_ReserveSet(self, e: ReserveSet) -> None:
        self.reserve = Money.from_dict(e.reserve)

    def _apply_ClaimUnderReview(self, e: ClaimUnderReview) -> None:
        self.state = ClaimState.UNDER_REVIEW

    def _apply_ClaimPayoutProposed(self, e: ClaimPayoutProposed) -> None:
        self.state = ClaimState.PAYOUT_PROPOSED
        self.approved_amount = Money.from_dict(e.approved_amount)
        self.runbook_id = e.runbook_id

    def _apply_ClaimDenied(self, e: ClaimDenied) -> None:
        self.state = ClaimState.DENIED

    def _apply_ClaimClosed(self, e: ClaimClosed) -> None:
        self.state = ClaimState.CLOSED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "claimId": self.aggregate_id,
            "state": self.state.value,
            "policyId": self.policy_id,
            "lossAmount": self.loss_amount.to_dict() if self.loss_amount else None,
            "reserve": self.reserve.to_dict() if self.reserve else None,
            "approvedAmount": (
                self.approved_amount.to_dict() if self.approved_amount else None
            ),
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- RatingTable


@dataclass
class RatingTable:
    aggregate_id: str
    state: TableState = TableState.DRAFT
    name: str = ""
    product: Product = Product.PROPERTY
    rates: Dict[str, Decimal] = field(default_factory=dict)
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        name: str,
        product: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[RatingTable, RatingTableCreated]":
        if not name:
            raise InsureError("rating table name is required")
        try:
            prod = Product(product)
        except ValueError as exc:
            raise InsureError(f"unsupported product {product!r}") from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = RatingTableCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            name=name,
            product=prod.value,
        )
        table = cls(aggregate_id=agg_id)
        table.apply(evt)
        return table, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "RatingTable":
        table = cls(aggregate_id=aggregate_id)
        for e in events:
            table.apply(e)
        return table

    def add_rate(
        self, *, peril: str, base_rate: "str | Decimal", correlation_id: str
    ) -> RatingRateAdded:
        if self.state != TableState.DRAFT:
            raise InsureError("rates can only be added to a DRAFT rating table")
        if not peril:
            raise InsureError("peril is required")
        try:
            rate = parse_rate(base_rate)
        except PremiumError as exc:
            raise InsureError(str(exc)) from exc
        evt = RatingRateAdded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            peril=peril.lower(),
            base_rate=str(rate),
        )
        self.apply(evt)
        return evt

    def publish(self, *, correlation_id: str) -> RatingTablePublished:
        if self.state != TableState.DRAFT:
            raise InsureError("only a DRAFT rating table can be published")
        if not self.rates:
            raise InsureError("cannot publish a rating table with no rates")
        evt = RatingTablePublished(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            rate_count=len(self.rates),
        )
        self.apply(evt)
        return evt

    def supersede(self, *, reason: str, correlation_id: str) -> RatingTableSuperseded:
        if self.state != TableState.PUBLISHED:
            raise InsureError("only a PUBLISHED rating table can be superseded")
        evt = RatingTableSuperseded(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def rate_for(self, peril: str) -> Decimal:
        key = (peril or "").lower()
        if key not in self.rates:
            raise InsureError(f"no rate configured for peril {peril!r}")
        return self.rates[key]

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise InsureError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_RatingTableCreated(self, e: RatingTableCreated) -> None:
        self.state = TableState.DRAFT
        self.name = e.name
        self.product = Product(e.product)

    def _apply_RatingRateAdded(self, e: RatingRateAdded) -> None:
        self.rates[e.peril] = Decimal(e.base_rate)

    def _apply_RatingTablePublished(self, e: RatingTablePublished) -> None:
        self.state = TableState.PUBLISHED

    def _apply_RatingTableSuperseded(self, e: RatingTableSuperseded) -> None:
        self.state = TableState.SUPERSEDED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "tableId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "product": self.product.value,
            "rates": {p: str(r) for p, r in self.rates.items()},
            "version": self.version,
        }


# --------------------------------------------------------------------------- helpers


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
