"""KoreFees domain — event-sourced fee schedules & assessment, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``FeeSchedule`` — a named catalogue of fee rules (FLAT / PERCENTAGE /
    TIERED). Lifecycle DRAFT -> PUBLISHED -> RETIRED. Rules are added while
    DRAFT; ``quote`` computes a fee for a base amount using the real fee engine
    (read-only). A PUBLISHED schedule is immutable.

  * ``FeeAssessment`` — the fees assessed against a reference (e.g. a
    transaction). Lifecycle DRAFT -> ASSESSED -> CHARGE_PROPOSED (gated) ->
    CHARGED, with WAIVED reachable before charge. Charges are added while DRAFT;
    ``assess`` freezes the total. Charging NEVER happens here — an assessed set
    reaches CHARGE_PROPOSED and STOPS; the collection is a gated runbook.

  * ``Rebate`` — a fee rebate raised against an assessment. Lifecycle DRAFT ->
    APPROVED -> PAYOUT_PROPOSED (gated) -> SETTLED. Payout NEVER happens here.

Money is exact ``Money``; fee math is exact-decimal. Invalid transitions RAISE
(``FeeDomainError``). Nothing moves value; every payout is proposed and gated.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from fees import FeeError, flat_fee, percentage_fee, tiered_fee
from money import Money

__all__ = [
    "FeeDomainError",
    "ScheduleState",
    "AssessmentState",
    "RebateState",
    "FeeMethod",
    "DomainEvent",
    "ScheduleCreated",
    "RuleAdded",
    "SchedulePublished",
    "ScheduleRetired",
    "AssessmentCreated",
    "ChargeAdded",
    "AssessmentAssessed",
    "AssessmentChargeProposed",
    "AssessmentCharged",
    "AssessmentWaived",
    "RebateCreated",
    "RebateApproved",
    "RebatePayoutProposed",
    "RebateSettled",
    "FeeSchedule",
    "FeeAssessment",
    "Rebate",
]

SOURCE = "korefees"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FeeDomainError(Exception):
    """Raised on any invalid fee-domain transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class FeeMethod(str, enum.Enum):
    FLAT = "flat"
    PERCENTAGE = "percentage"
    TIERED = "tiered"


class ScheduleState(str, enum.Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    RETIRED = "retired"


class AssessmentState(str, enum.Enum):
    DRAFT = "draft"
    ASSESSED = "assessed"
    CHARGE_PROPOSED = "charge_proposed"  # gated
    CHARGED = "charged"
    WAIVED = "waived"


class RebateState(str, enum.Enum):
    DRAFT = "draft"
    APPROVED = "approved"
    PAYOUT_PROPOSED = "payout_proposed"  # gated
    SETTLED = "settled"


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
        return f"korenet.fees.{snake}.v1"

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


# -- FeeSchedule events


@dataclass(frozen=True)
class ScheduleCreated(DomainEvent):
    name: str = ""
    currency: str = ""


@dataclass(frozen=True)
class RuleAdded(DomainEvent):
    code: str = ""
    method: str = "flat"
    params: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class SchedulePublished(DomainEvent):
    pass


@dataclass(frozen=True)
class ScheduleRetired(DomainEvent):
    reason: str = ""


# -- FeeAssessment events


@dataclass(frozen=True)
class AssessmentCreated(DomainEvent):
    reference: str = ""
    currency: str = ""


@dataclass(frozen=True)
class ChargeAdded(DomainEvent):
    code: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AssessmentAssessed(DomainEvent):
    total: Dict[str, Any] = field(default_factory=dict)
    count: int = 0


@dataclass(frozen=True)
class AssessmentChargeProposed(DomainEvent):
    runbook_id: str = ""
    total: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AssessmentCharged(DomainEvent):
    charge_reference: str = ""


@dataclass(frozen=True)
class AssessmentWaived(DomainEvent):
    reason: str = ""


# -- Rebate events


@dataclass(frozen=True)
class RebateCreated(DomainEvent):
    assessment_id: str = ""
    currency: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)
    reason: str = ""


@dataclass(frozen=True)
class RebateApproved(DomainEvent):
    approver: str = ""


@dataclass(frozen=True)
class RebatePayoutProposed(DomainEvent):
    runbook_id: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RebateSettled(DomainEvent):
    settlement_reference: str = ""


# --------------------------------------------------------------------------- FeeSchedule


@dataclass
class FeeSchedule:
    aggregate_id: str
    state: ScheduleState = ScheduleState.DRAFT
    name: str = ""
    currency: str = ""
    rules: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        name: str,
        currency: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[FeeSchedule, ScheduleCreated]":
        if not name:
            raise FeeDomainError("schedule name is required")
        try:
            Money.zero(currency)
        except Exception as exc:
            raise FeeDomainError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = ScheduleCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            name=name,
            currency=currency.upper(),
        )
        sch = cls(aggregate_id=agg_id)
        sch.apply(evt)
        return sch, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "FeeSchedule":
        sch = cls(aggregate_id=aggregate_id)
        for e in events:
            sch.apply(e)
        return sch

    def add_rule(
        self, *, code: str, method: str, params: Dict[str, Any], correlation_id: str
    ) -> RuleAdded:
        if self.state != ScheduleState.DRAFT:
            raise FeeDomainError("rules can only be added to a DRAFT schedule")
        if not code:
            raise FeeDomainError("rule code is required")
        if code in self.rules:
            raise FeeDomainError(f"rule {code} already exists")
        try:
            fm = FeeMethod(method)
        except ValueError as exc:
            raise FeeDomainError(f"unknown fee method: {method}") from exc
        self._validate_params(fm, params)
        evt = RuleAdded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            code=code,
            method=fm.value,
            params=params,
        )
        self.apply(evt)
        return evt

    def _validate_params(self, method: FeeMethod, params: Dict[str, Any]) -> None:
        try:
            if method == FeeMethod.FLAT:
                Money.from_dict(params["amount"])
            elif method == FeeMethod.PERCENTAGE:
                Decimal(str(params["rate"]))
                for cap in ("minimum", "maximum"):
                    if params.get(cap) is not None:
                        Money.from_dict(params[cap])
            elif method == FeeMethod.TIERED:
                tiers = params["tiers"]
                if not tiers:
                    raise FeeDomainError("tiered rule requires tiers")
                for upper, rate in tiers:
                    if upper is not None:
                        Decimal(str(upper))
                    Decimal(str(rate))
        except FeeDomainError:
            raise
        except (KeyError, Exception) as exc:
            raise FeeDomainError(f"invalid params for {method.value}: {exc}") from exc

    def publish(self, *, correlation_id: str) -> SchedulePublished:
        if self.state != ScheduleState.DRAFT:
            raise FeeDomainError("only a DRAFT schedule can be published")
        if not self.rules:
            raise FeeDomainError("cannot publish an empty schedule")
        evt = SchedulePublished(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def retire(self, *, reason: str = "", correlation_id: str) -> ScheduleRetired:
        if self.state != ScheduleState.PUBLISHED:
            raise FeeDomainError("only a PUBLISHED schedule can be retired")
        evt = ScheduleRetired(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def quote(self, code: str, base: Money) -> Money:
        """Read-only fee quote for a rule against a base amount."""
        if code not in self.rules:
            raise FeeDomainError(f"unknown rule: {code}")
        if not isinstance(base, Money) or base.currency != self.currency:
            raise FeeDomainError("base currency must match schedule currency")
        rule = self.rules[code]
        method = FeeMethod(rule["method"])
        p = rule["params"]
        try:
            if method == FeeMethod.FLAT:
                return flat_fee(Money.from_dict(p["amount"]))
            if method == FeeMethod.PERCENTAGE:
                minimum = Money.from_dict(p["minimum"]) if p.get("minimum") else None
                maximum = Money.from_dict(p["maximum"]) if p.get("maximum") else None
                return percentage_fee(base, p["rate"], minimum, maximum)
            tiers = [(t[0], t[1]) for t in p["tiers"]]
            return tiered_fee(base, tiers)
        except FeeError as exc:
            raise FeeDomainError(str(exc)) from exc

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise FeeDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_ScheduleCreated(self, e: ScheduleCreated) -> None:
        self.state = ScheduleState.DRAFT
        self.name = e.name
        self.currency = e.currency

    def _apply_RuleAdded(self, e: RuleAdded) -> None:
        self.rules[e.code] = {"method": e.method, "params": e.params}

    def _apply_SchedulePublished(self, e: SchedulePublished) -> None:
        self.state = ScheduleState.PUBLISHED

    def _apply_ScheduleRetired(self, e: ScheduleRetired) -> None:
        self.state = ScheduleState.RETIRED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "scheduleId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "currency": self.currency,
            "ruleCount": len(self.rules),
            "rules": {
                code: {"method": r["method"], "params": r["params"]}
                for code, r in self.rules.items()
            },
            "version": self.version,
        }


# --------------------------------------------------------------------------- FeeAssessment


@dataclass
class FeeAssessment:
    aggregate_id: str
    state: AssessmentState = AssessmentState.DRAFT
    reference: str = ""
    currency: str = ""
    charges: List[Dict[str, Any]] = field(default_factory=list)
    total: Optional[Money] = None
    charge_reference: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        reference: str,
        currency: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[FeeAssessment, AssessmentCreated]":
        if not reference:
            raise FeeDomainError("reference is required")
        try:
            Money.zero(currency)
        except Exception as exc:
            raise FeeDomainError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = AssessmentCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            reference=reference,
            currency=currency.upper(),
        )
        a = cls(aggregate_id=agg_id)
        a.apply(evt)
        return a, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "FeeAssessment":
        a = cls(aggregate_id=aggregate_id)
        for e in events:
            a.apply(e)
        return a

    def add_charge(
        self, *, code: str, amount: Money, correlation_id: str
    ) -> ChargeAdded:
        if self.state != AssessmentState.DRAFT:
            raise FeeDomainError("charges can only be added to a DRAFT assessment")
        if not code:
            raise FeeDomainError("charge code is required")
        if not isinstance(amount, Money) or amount.currency != self.currency:
            raise FeeDomainError("charge currency must match assessment currency")
        if amount.is_negative:
            raise FeeDomainError("charge must be non-negative")
        evt = ChargeAdded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            code=code,
            amount=amount.to_dict(),
        )
        self.apply(evt)
        return evt

    def assess(self, *, correlation_id: str) -> AssessmentAssessed:
        if self.state != AssessmentState.DRAFT:
            raise FeeDomainError("only a DRAFT assessment can be assessed")
        if not self.charges:
            raise FeeDomainError("cannot assess with no charges")
        total = Money.zero(self.currency)
        for c in self.charges:
            total = total.add(Money.from_dict(c["amount"]))
        evt = AssessmentAssessed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            total=total.to_dict(),
            count=len(self.charges),
        )
        self.apply(evt)
        return evt

    def propose_charge(
        self, *, runbook_id: str, correlation_id: str
    ) -> AssessmentChargeProposed:
        """Assessed set -> PROPOSE the collection. Never charges here."""
        if self.state != AssessmentState.ASSESSED:
            raise FeeDomainError("charge can only be proposed for an ASSESSED set")
        evt = AssessmentChargeProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            total=self.total.to_dict(),  # type: ignore[union-attr]
        )
        self.apply(evt)
        return evt

    def mark_charged(
        self, *, charge_reference: str, correlation_id: str
    ) -> AssessmentCharged:
        if self.state != AssessmentState.CHARGE_PROPOSED:
            raise FeeDomainError("only a charge-proposed assessment can be charged")
        if not charge_reference:
            raise FeeDomainError("charge_reference is required")
        evt = AssessmentCharged(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            charge_reference=charge_reference,
        )
        self.apply(evt)
        return evt

    def waive(self, *, reason: str, correlation_id: str) -> AssessmentWaived:
        if self.state not in (AssessmentState.DRAFT, AssessmentState.ASSESSED):
            raise FeeDomainError("only a DRAFT or ASSESSED assessment can be waived")
        evt = AssessmentWaived(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise FeeDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_AssessmentCreated(self, e: AssessmentCreated) -> None:
        self.state = AssessmentState.DRAFT
        self.reference = e.reference
        self.currency = e.currency

    def _apply_ChargeAdded(self, e: ChargeAdded) -> None:
        self.charges.append({"code": e.code, "amount": e.amount})

    def _apply_AssessmentAssessed(self, e: AssessmentAssessed) -> None:
        self.state = AssessmentState.ASSESSED
        self.total = Money.from_dict(e.total)

    def _apply_AssessmentChargeProposed(self, e: AssessmentChargeProposed) -> None:
        self.state = AssessmentState.CHARGE_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_AssessmentCharged(self, e: AssessmentCharged) -> None:
        self.state = AssessmentState.CHARGED
        self.charge_reference = e.charge_reference

    def _apply_AssessmentWaived(self, e: AssessmentWaived) -> None:
        self.state = AssessmentState.WAIVED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "assessmentId": self.aggregate_id,
            "state": self.state.value,
            "reference": self.reference,
            "currency": self.currency,
            "charges": [
                {"code": c["code"], "amount": c["amount"]} for c in self.charges
            ],
            "total": self.total.to_dict() if self.total else None,
            "chargeReference": self.charge_reference,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- Rebate


@dataclass
class Rebate:
    aggregate_id: str
    state: RebateState = RebateState.DRAFT
    assessment_id: str = ""
    currency: str = ""
    amount: Optional[Money] = None
    reason: str = ""
    approver: str = ""
    settlement_reference: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        assessment_id: str,
        amount: Money,
        reason: str = "",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[Rebate, RebateCreated]":
        if not assessment_id:
            raise FeeDomainError("assessment_id is required")
        if not isinstance(amount, Money) or not amount.is_positive:
            raise FeeDomainError("amount must be a positive Money")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = RebateCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            assessment_id=assessment_id,
            currency=amount.currency,
            amount=amount.to_dict(),
            reason=reason,
        )
        r = cls(aggregate_id=agg_id)
        r.apply(evt)
        return r, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Rebate":
        r = cls(aggregate_id=aggregate_id)
        for e in events:
            r.apply(e)
        return r

    def approve(self, *, approver: str, correlation_id: str) -> RebateApproved:
        if self.state != RebateState.DRAFT:
            raise FeeDomainError("only a DRAFT rebate can be approved")
        if not approver:
            raise FeeDomainError("approver is required")
        evt = RebateApproved(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            approver=approver,
        )
        self.apply(evt)
        return evt

    def propose_payout(
        self, *, runbook_id: str, correlation_id: str
    ) -> RebatePayoutProposed:
        """Approved rebate -> PROPOSE a payout. Never pays out here."""
        if self.state != RebateState.APPROVED:
            raise FeeDomainError("payout can only be proposed for an APPROVED rebate")
        evt = RebatePayoutProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            amount=self.amount.to_dict(),  # type: ignore[union-attr]
        )
        self.apply(evt)
        return evt

    def mark_settled(
        self, *, settlement_reference: str, correlation_id: str
    ) -> RebateSettled:
        if self.state != RebateState.PAYOUT_PROPOSED:
            raise FeeDomainError("only a payout-proposed rebate can be settled")
        if not settlement_reference:
            raise FeeDomainError("settlement_reference is required")
        evt = RebateSettled(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            settlement_reference=settlement_reference,
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise FeeDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_RebateCreated(self, e: RebateCreated) -> None:
        self.state = RebateState.DRAFT
        self.assessment_id = e.assessment_id
        self.currency = e.currency
        self.amount = Money.from_dict(e.amount)
        self.reason = e.reason

    def _apply_RebateApproved(self, e: RebateApproved) -> None:
        self.state = RebateState.APPROVED
        self.approver = e.approver

    def _apply_RebatePayoutProposed(self, e: RebatePayoutProposed) -> None:
        self.state = RebateState.PAYOUT_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_RebateSettled(self, e: RebateSettled) -> None:
        self.state = RebateState.SETTLED
        self.settlement_reference = e.settlement_reference

    def snapshot(self) -> Dict[str, Any]:
        return {
            "rebateId": self.aggregate_id,
            "state": self.state.value,
            "assessmentId": self.assessment_id,
            "currency": self.currency,
            "amount": self.amount.to_dict() if self.amount else None,
            "reason": self.reason,
            "approver": self.approver,
            "settlementReference": self.settlement_reference,
            "runbookId": self.runbook_id,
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
