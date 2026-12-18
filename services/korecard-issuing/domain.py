"""KoreCard issuing domain — event-sourced, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``Card`` — a virtual/physical payment card. Lifecycle:
    REQUESTED -> ISSUED -> ACTIVE <-> FROZEN -> CLOSED. Issuance generates a
    scheme-valid PAN once (returned to the caller, NEVER persisted); the aggregate
    stores only the network token, BIN and last-4. Carries spending controls.

  * ``Authorization`` — a single real-time authorization decision produced by the
    deterministic controls engine (APPROVED / DECLINED). An authorization is a
    decision + available-balance hold; it moves NO money. Clearing is proposed
    only: an APPROVED authorization can reach CAPTURE_PROPOSED (gated) or be
    REVERSED.

  * ``Dispute`` — a chargeback lifecycle: OPEN -> EVIDENCE_SUBMITTED ->
    RESOLVED_CARDHOLDER | RESOLVED_MERCHANT. A cardholder-favourable resolution
    proposes a gated refund; nothing refunds here.

Money is exact ``Money`` (Decimal). Invalid transitions RAISE (``CardError``).
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

from controls import (AuthorizationContext, AuthorizationRequest, ControlsError,
                      Decision, SpendingControls, evaluate_authorization)
from money import Money
from pan import PanError, generate_pan, last4_of, tokenize_pan

__all__ = [
    "CardError", "CardStatus", "AuthState", "DisputeState", "DomainEvent",
    "CardRequested", "CardIssued", "CardActivated", "CardFrozen", "CardUnfrozen",
    "CardControlsSet", "CardClosed",
    "AuthorizationEvaluated", "AuthorizationCaptureProposed", "AuthorizationReversed",
    "DisputeOpened", "DisputeEvidenceSubmitted", "DisputeResolved",
    "Card", "Authorization", "Dispute",
]

SOURCE = "korecard-issuing"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CardError(Exception):
    """Raised on any invalid card / authorization / dispute transition (fail-closed)."""


class CardStatus(str, enum.Enum):
    REQUESTED = "requested"
    ISSUED = "issued"
    ACTIVE = "active"
    FROZEN = "frozen"
    CLOSED = "closed"


class AuthState(str, enum.Enum):
    APPROVED = "approved"
    DECLINED = "declined"
    CAPTURE_PROPOSED = "capture_proposed"   # gated, terminal here
    REVERSED = "reversed"


class DisputeState(str, enum.Enum):
    OPEN = "open"
    EVIDENCE_SUBMITTED = "evidence_submitted"
    RESOLVED_CARDHOLDER = "resolved_cardholder"
    RESOLVED_MERCHANT = "resolved_merchant"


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
        snake = "".join(("_" + c.lower()) if c.isupper() else c for c in name).lstrip("_")
        return f"korenet.card.{snake}.v1"

    def envelope(self) -> Dict[str, Any]:
        payload = {k: v for k, v in self.__dict__.items()
                   if k not in {"aggregate_id", "correlation_id", "event_id", "occurred_at"}}
        return {
            "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
            "eventId": self.event_id, "eventType": self.event_type,
            "aggregateId": self.aggregate_id, "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at.isoformat(), "source": SOURCE,
            "payload": _jsonable(payload),
        }


# -- Card events

@dataclass(frozen=True)
class CardRequested(DomainEvent):
    cardholder: str = ""
    kore_id: str = ""
    currency: str = ""
    card_type: str = "virtual"
    scheme: str = "visa"
    bin: str = ""


@dataclass(frozen=True)
class CardIssued(DomainEvent):
    token: str = ""
    bin: str = ""
    last4: str = ""
    expiry: str = ""       # YYYY-MM. NOTE: the clear PAN is NEVER stored in an event.


@dataclass(frozen=True)
class CardActivated(DomainEvent):
    pass


@dataclass(frozen=True)
class CardFrozen(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class CardUnfrozen(DomainEvent):
    pass


@dataclass(frozen=True)
class CardControlsSet(DomainEvent):
    controls: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CardClosed(DomainEvent):
    reason: str = ""


# -- Authorization events

@dataclass(frozen=True)
class AuthorizationEvaluated(DomainEvent):
    card_token: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)
    mcc: str = ""
    country: str = ""
    channel: str = ""
    merchant: str = ""
    approved: bool = False
    declines: List[Dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class AuthorizationCaptureProposed(DomainEvent):
    runbook_id: str = ""


@dataclass(frozen=True)
class AuthorizationReversed(DomainEvent):
    reason: str = ""


# -- Dispute events

@dataclass(frozen=True)
class DisputeOpened(DomainEvent):
    authorization_id: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)
    reason_code: str = ""


@dataclass(frozen=True)
class DisputeEvidenceSubmitted(DomainEvent):
    evidence: str = ""


@dataclass(frozen=True)
class DisputeResolved(DomainEvent):
    outcome: str = ""            # "cardholder" | "merchant"
    refund_runbook_id: str = ""


# --------------------------------------------------------------------------- Card

@dataclass
class Card:
    aggregate_id: str
    status: CardStatus = CardStatus.REQUESTED
    cardholder: str = ""
    kore_id: str = ""
    currency: str = ""
    card_type: str = "virtual"
    scheme: str = "visa"
    bin: str = ""
    token: str = ""
    last4: str = ""
    expiry: str = ""
    controls: Dict[str, Any] = field(default_factory=dict)
    version: int = 0
    # transient: the clear PAN, present only on the instance that just issued it.
    _issued_pan: Optional[str] = field(default=None, repr=False, compare=False)

    _TYPES = ("virtual", "physical")

    @classmethod
    def request(cls, *, cardholder: str, currency: str, bin: str, kore_id: str = "",
                card_type: str = "virtual", scheme: str = "visa", correlation_id: str,
                aggregate_id: Optional[str] = None) -> "Tuple[Card, CardRequested]":
        if not cardholder:
            raise CardError("cardholder is required")
        Money.zero(currency)  # validates currency (raises MoneyError -> caught by callers)
        if card_type not in cls._TYPES:
            raise CardError(f"invalid card_type: {card_type!r} (allowed: {cls._TYPES})")
        if not bin.isdigit() or not (6 <= len(bin) <= 8):
            raise CardError("bin must be 6-8 digits")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = CardRequested(aggregate_id=agg_id, correlation_id=correlation_id,
                            cardholder=cardholder, kore_id=kore_id, currency=currency.upper(),
                            card_type=card_type, scheme=scheme, bin=bin)
        card = cls(aggregate_id=agg_id)
        card.apply(evt)
        return card, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Card":
        card = cls(aggregate_id=aggregate_id)
        for e in events:
            card.apply(e)
        return card

    # -- commands ----------------------------------------------------------------

    def issue(self, *, issue_date: date, validity_years: int = 3, pan_length: int = 16,
              correlation_id: str) -> CardIssued:
        """Generate a scheme-valid PAN (returned once via ``_issued_pan``, never stored)."""
        if self.status != CardStatus.REQUESTED:
            raise CardError(f"can only issue a REQUESTED card (status={self.status.value})")
        if not (1 <= validity_years <= 10):
            raise CardError("validity_years must be 1-10")
        try:
            pan = generate_pan(self.bin, pan_length)
            token = tokenize_pan(pan)
            last4 = last4_of(pan)
        except PanError as exc:
            raise CardError(str(exc)) from exc
        exp_year = issue_date.year + validity_years
        expiry = f"{exp_year:04d}-{issue_date.month:02d}"
        evt = CardIssued(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                         token=token, bin=self.bin, last4=last4, expiry=expiry)
        self.apply(evt)
        self._issued_pan = pan   # transient, PCI: not persisted, not in the event
        return evt

    def activate(self, *, correlation_id: str) -> CardActivated:
        if self.status not in (CardStatus.ISSUED, CardStatus.FROZEN):
            raise CardError(f"can only activate an ISSUED/FROZEN card (status={self.status.value})")
        evt = CardActivated(aggregate_id=self.aggregate_id, correlation_id=correlation_id)
        self.apply(evt)
        return evt

    def freeze(self, *, reason: str, correlation_id: str) -> CardFrozen:
        if self.status not in (CardStatus.ACTIVE, CardStatus.ISSUED):
            raise CardError(f"can only freeze an ACTIVE/ISSUED card (status={self.status.value})")
        evt = CardFrozen(aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason)
        self.apply(evt)
        return evt

    def unfreeze(self, *, correlation_id: str) -> CardUnfrozen:
        if self.status != CardStatus.FROZEN:
            raise CardError("only a FROZEN card can be unfrozen")
        evt = CardUnfrozen(aggregate_id=self.aggregate_id, correlation_id=correlation_id)
        self.apply(evt)
        return evt

    def set_controls(self, *, controls: Mapping[str, Any], correlation_id: str) -> CardControlsSet:
        if self.status == CardStatus.CLOSED:
            raise CardError("cannot set controls on a CLOSED card")
        try:
            parsed = SpendingControls.from_dict(dict(controls), self.currency)
        except ControlsError as exc:
            raise CardError(str(exc)) from exc
        evt = CardControlsSet(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                              controls=parsed.to_dict())
        self.apply(evt)
        return evt

    def close(self, *, reason: str, correlation_id: str) -> CardClosed:
        if self.status == CardStatus.CLOSED:
            raise CardError("card already closed")
        evt = CardClosed(aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason)
        self.apply(evt)
        return evt

    # -- application -------------------------------------------------------------

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CardError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_CardRequested(self, e: CardRequested) -> None:
        self.status = CardStatus.REQUESTED
        self.cardholder = e.cardholder
        self.kore_id = e.kore_id
        self.currency = e.currency
        self.card_type = e.card_type
        self.scheme = e.scheme
        self.bin = e.bin

    def _apply_CardIssued(self, e: CardIssued) -> None:
        self.status = CardStatus.ISSUED
        self.token = e.token
        self.bin = e.bin
        self.last4 = e.last4
        self.expiry = e.expiry

    def _apply_CardActivated(self, e: CardActivated) -> None:
        self.status = CardStatus.ACTIVE

    def _apply_CardFrozen(self, e: CardFrozen) -> None:
        self.status = CardStatus.FROZEN

    def _apply_CardUnfrozen(self, e: CardUnfrozen) -> None:
        self.status = CardStatus.ACTIVE

    def _apply_CardControlsSet(self, e: CardControlsSet) -> None:
        self.controls = dict(e.controls)

    def _apply_CardClosed(self, e: CardClosed) -> None:
        self.status = CardStatus.CLOSED

    # -- helpers -----------------------------------------------------------------

    def spending_controls(self) -> SpendingControls:
        if self.controls:
            return SpendingControls.from_dict(self.controls, self.currency)
        return SpendingControls(currency=self.currency)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id, "status": self.status.value,
            "cardholder": self.cardholder, "koreId": self.kore_id, "currency": self.currency,
            "cardType": self.card_type, "scheme": self.scheme, "bin": self.bin,
            "token": self.token, "last4": self.last4, "expiry": self.expiry,
            "panMasked": f"{self.bin}******{self.last4}" if self.last4 else None,
            "controls": self.controls or None, "version": self.version,
        }


# --------------------------------------------------------------------------- Authorization

@dataclass
class Authorization:
    aggregate_id: str
    state: AuthState = AuthState.DECLINED
    card_token: str = ""
    amount: Optional[Money] = None
    mcc: str = ""
    country: str = ""
    channel: str = ""
    merchant: str = ""
    approved: bool = False
    declines: Tuple[Dict[str, Any], ...] = ()
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def authorize(cls, *, card_token: str, controls: SpendingControls,
                  request: AuthorizationRequest, context: AuthorizationContext,
                  correlation_id: str,
                  aggregate_id: Optional[str] = None) -> "Tuple[Authorization, AuthorizationEvaluated, Decision]":
        try:
            decision = evaluate_authorization(controls, request, context)
        except ControlsError as exc:
            raise CardError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = AuthorizationEvaluated(
            aggregate_id=agg_id, correlation_id=correlation_id, card_token=card_token,
            amount=request.amount.to_dict(), mcc=request.mcc, country=request.country,
            channel=request.channel, merchant=request.merchant, approved=decision.approved,
            declines=[d.to_dict() for d in decision.declines])
        auth = cls(aggregate_id=agg_id)
        auth.apply(evt)
        return auth, evt, decision

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Authorization":
        a = cls(aggregate_id=aggregate_id)
        for e in events:
            a.apply(e)
        return a

    def propose_capture(self, *, runbook_id: str, correlation_id: str) -> AuthorizationCaptureProposed:
        """Approved authorization -> PROPOSE capture/clearing. Never captures here."""
        if self.state != AuthState.APPROVED:
            raise CardError("only an APPROVED authorization can be captured")
        evt = AuthorizationCaptureProposed(aggregate_id=self.aggregate_id,
                                           correlation_id=correlation_id, runbook_id=runbook_id)
        self.apply(evt)
        return evt

    def reverse(self, *, reason: str, correlation_id: str) -> AuthorizationReversed:
        if self.state != AuthState.APPROVED:
            raise CardError("only an APPROVED authorization can be reversed")
        evt = AuthorizationReversed(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                    reason=reason)
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CardError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_AuthorizationEvaluated(self, e: AuthorizationEvaluated) -> None:
        self.card_token = e.card_token
        self.amount = Money.from_dict(e.amount)
        self.mcc = e.mcc
        self.country = e.country
        self.channel = e.channel
        self.merchant = e.merchant
        self.approved = e.approved
        self.declines = tuple(e.declines)
        self.state = AuthState.APPROVED if e.approved else AuthState.DECLINED

    def _apply_AuthorizationCaptureProposed(self, e: AuthorizationCaptureProposed) -> None:
        self.state = AuthState.CAPTURE_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_AuthorizationReversed(self, e: AuthorizationReversed) -> None:
        self.state = AuthState.REVERSED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id, "state": self.state.value,
            "cardToken": self.card_token,
            "amount": self.amount.to_dict() if self.amount else None,
            "mcc": self.mcc, "country": self.country, "channel": self.channel,
            "merchant": self.merchant, "approved": self.approved,
            "declines": list(self.declines), "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- Dispute

@dataclass
class Dispute:
    aggregate_id: str
    state: DisputeState = DisputeState.OPEN
    authorization_id: str = ""
    amount: Optional[Money] = None
    reason_code: str = ""
    evidence: str = ""
    outcome: str = ""
    refund_runbook_id: str = ""
    version: int = 0

    @classmethod
    def open(cls, *, authorization_id: str, amount: Money, reason_code: str,
             correlation_id: str,
             aggregate_id: Optional[str] = None) -> "Tuple[Dispute, DisputeOpened]":
        if not authorization_id:
            raise CardError("authorization_id is required")
        if not isinstance(amount, Money) or not amount.is_positive:
            raise CardError("dispute amount must be a positive Money")
        if not reason_code:
            raise CardError("reason_code is required")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = DisputeOpened(aggregate_id=agg_id, correlation_id=correlation_id,
                            authorization_id=authorization_id, amount=amount.to_dict(),
                            reason_code=reason_code)
        dsp = cls(aggregate_id=agg_id)
        dsp.apply(evt)
        return dsp, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Dispute":
        d = cls(aggregate_id=aggregate_id)
        for e in events:
            d.apply(e)
        return d

    def submit_evidence(self, *, evidence: str, correlation_id: str) -> DisputeEvidenceSubmitted:
        if self.state != DisputeState.OPEN:
            raise CardError(f"evidence can only be submitted on an OPEN dispute "
                            f"(state={self.state.value})")
        if not evidence:
            raise CardError("evidence is required")
        evt = DisputeEvidenceSubmitted(aggregate_id=self.aggregate_id,
                                       correlation_id=correlation_id, evidence=evidence)
        self.apply(evt)
        return evt

    def resolve(self, *, outcome: str, refund_runbook_id: str = "",
                correlation_id: str) -> DisputeResolved:
        if self.state in (DisputeState.RESOLVED_CARDHOLDER, DisputeState.RESOLVED_MERCHANT):
            raise CardError("dispute already resolved")
        if outcome not in ("cardholder", "merchant"):
            raise CardError("outcome must be 'cardholder' or 'merchant'")
        evt = DisputeResolved(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, outcome=outcome,
            refund_runbook_id=refund_runbook_id if outcome == "cardholder" else "")
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise CardError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_DisputeOpened(self, e: DisputeOpened) -> None:
        self.state = DisputeState.OPEN
        self.authorization_id = e.authorization_id
        self.amount = Money.from_dict(e.amount)
        self.reason_code = e.reason_code

    def _apply_DisputeEvidenceSubmitted(self, e: DisputeEvidenceSubmitted) -> None:
        self.state = DisputeState.EVIDENCE_SUBMITTED
        self.evidence = e.evidence

    def _apply_DisputeResolved(self, e: DisputeResolved) -> None:
        self.state = (DisputeState.RESOLVED_CARDHOLDER if e.outcome == "cardholder"
                      else DisputeState.RESOLVED_MERCHANT)
        self.outcome = e.outcome
        self.refund_runbook_id = e.refund_runbook_id

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id, "state": self.state.value,
            "authorizationId": self.authorization_id,
            "amount": self.amount.to_dict() if self.amount else None,
            "reasonCode": self.reason_code, "evidence": self.evidence or None,
            "outcome": self.outcome or None, "refundRunbookId": self.refund_runbook_id or None,
            "version": self.version,
        }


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
