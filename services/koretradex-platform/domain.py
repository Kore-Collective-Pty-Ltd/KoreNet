"""KoreTradeX trade-finance domain — event-sourced, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``LetterOfCredit`` — a UCP 600 documentary credit. Lifecycle:
    DRAFT -> ISSUED -> DOCS_PRESENTED -> EXAMINED_COMPLIANT | EXAMINED_DISCREPANT
    -> PAYMENT_PROPOSED (compliant only) | REJECTED. Examination runs the real
    UCP 600 engine (``ucp.examine_presentation``). Payment is NEVER executed here
    — a compliant credit reaches PAYMENT_PROPOSED and STOPS; the actual payment is
    a gated runbook action.

  * ``Invoice`` — a receivable / supply-chain-finance instrument. Lifecycle:
    REGISTERED -> VERIFIED -> FINANCE_PROPOSED -> SETTLEMENT_PROPOSED, or DISPUTED
    / WRITTEN_OFF. Financing uses the exact ``finance.compute_advance`` quote.
    Neither the advance nor the debtor settlement is executed here — both are
    proposed (gated).

  * ``CounterpartyProfile`` — a trading counterparty with a deterministic,
    explainable credit-risk assessment (``risk.score_counterparty``) and an
    exposure-vs-limit guard.

Money is exact ``Money`` (Decimal). Invalid transitions RAISE (``TradeError``).
No float touches money; nothing executes value movement.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from finance import FinanceError, compute_advance, day_span
from money import Money
from risk import RiskError, score_counterparty
from ucp import (CreditTerms, Presentation, PresentedDocument,
                 examine_presentation)

__all__ = [
    "TradeError", "LcState", "InvoiceState", "CounterpartyState", "DomainEvent",
    "LcDrafted", "LcIssued", "DocumentsPresented", "LcExamined", "LcPaymentProposed",
    "LcRejected", "LcCancelled",
    "InvoiceRegistered", "InvoiceVerified", "InvoiceFinanceProposed",
    "InvoiceSettlementProposed", "InvoiceDisputed", "InvoiceWrittenOff",
    "CounterpartyRegistered", "CounterpartyAssessed", "CounterpartyLimitSet",
    "CounterpartyExposureSet", "CounterpartySuspended", "CounterpartyReactivated",
    "LetterOfCredit", "Invoice", "CounterpartyProfile",
]

SOURCE = "koretradex-platform"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TradeError(Exception):
    """Raised on any invalid trade-finance transition (fail-closed)."""


# --------------------------------------------------------------------------- states

class LcState(str, enum.Enum):
    DRAFT = "draft"
    ISSUED = "issued"
    DOCS_PRESENTED = "docs_presented"
    EXAMINED_COMPLIANT = "examined_compliant"
    EXAMINED_DISCREPANT = "examined_discrepant"
    PAYMENT_PROPOSED = "payment_proposed"   # gated, terminal here
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class InvoiceState(str, enum.Enum):
    REGISTERED = "registered"
    VERIFIED = "verified"
    FINANCE_PROPOSED = "finance_proposed"
    SETTLEMENT_PROPOSED = "settlement_proposed"   # gated, terminal here
    DISPUTED = "disputed"
    WRITTEN_OFF = "written_off"


class CounterpartyState(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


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
        return f"korenet.trade.{snake}.v1"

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


# -- Letter of Credit events

@dataclass(frozen=True)
class LcDrafted(DomainEvent):
    applicant: str = ""
    beneficiary: str = ""
    issuing_bank: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)
    tolerance_pct: int = 0
    expiry_date: str = ""
    latest_shipment_date: str = ""
    presentation_period_days: int = 21
    required_documents: List[str] = field(default_factory=list)
    allow_partial_shipment: bool = False
    incoterm: str = ""
    description: str = ""


@dataclass(frozen=True)
class LcIssued(DomainEvent):
    pass


@dataclass(frozen=True)
class DocumentsPresented(DomainEvent):
    presentation_date: str = ""
    shipment_date: str = ""
    drawn_amount: Dict[str, Any] = field(default_factory=dict)
    documents: List[Dict[str, Any]] = field(default_factory=list)
    partial_shipment: bool = False


@dataclass(frozen=True)
class LcExamined(DomainEvent):
    compliant: bool = False
    discrepancies: List[Dict[str, Any]] = field(default_factory=list)
    examination_date: str = ""


@dataclass(frozen=True)
class LcPaymentProposed(DomainEvent):
    runbook_id: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LcRejected(DomainEvent):
    discrepancies: List[Dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class LcCancelled(DomainEvent):
    reason: str = ""


# -- Invoice events

@dataclass(frozen=True)
class InvoiceRegistered(DomainEvent):
    seller: str = ""
    debtor: str = ""
    face_amount: Dict[str, Any] = field(default_factory=dict)
    issue_date: str = ""
    due_date: str = ""
    program: str = "receivables"


@dataclass(frozen=True)
class InvoiceVerified(DomainEvent):
    pass


@dataclass(frozen=True)
class InvoiceFinanceProposed(DomainEvent):
    runbook_id: str = ""
    quote: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class InvoiceSettlementProposed(DomainEvent):
    runbook_id: str = ""


@dataclass(frozen=True)
class InvoiceDisputed(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class InvoiceWrittenOff(DomainEvent):
    reason: str = ""


# -- Counterparty events

@dataclass(frozen=True)
class CounterpartyRegistered(DomainEvent):
    name: str = ""
    country: str = ""
    kore_id: str = ""


@dataclass(frozen=True)
class CounterpartyAssessed(DomainEvent):
    features: Dict[str, Any] = field(default_factory=dict)
    score: int = 0
    band: str = ""
    assessment: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CounterpartyLimitSet(DomainEvent):
    limit: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CounterpartyExposureSet(DomainEvent):
    exposure: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CounterpartySuspended(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class CounterpartyReactivated(DomainEvent):
    pass


# --------------------------------------------------------------------------- LetterOfCredit

@dataclass
class LetterOfCredit:
    aggregate_id: str
    state: LcState = LcState.DRAFT
    applicant: str = ""
    beneficiary: str = ""
    issuing_bank: str = ""
    amount: Optional[Money] = None
    tolerance_pct: int = 0
    expiry_date: Optional[date] = None
    latest_shipment_date: Optional[date] = None
    presentation_period_days: int = 21
    required_documents: Tuple[str, ...] = ()
    allow_partial_shipment: bool = False
    incoterm: str = ""
    description: str = ""
    presentation: Optional[Presentation] = None
    discrepancies: Tuple[Dict[str, Any], ...] = ()
    drawn_amount: Optional[Money] = None
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def draft(cls, *, applicant: str, beneficiary: str, issuing_bank: str, amount: Money,
              expiry_date: date, latest_shipment_date: date,
              required_documents: Sequence[str], tolerance_pct: int = 0,
              presentation_period_days: int = 21, allow_partial_shipment: bool = False,
              incoterm: str = "", description: str = "", correlation_id: str,
              aggregate_id: Optional[str] = None) -> "Tuple[LetterOfCredit, LcDrafted]":
        if not applicant or not beneficiary or not issuing_bank:
            raise TradeError("applicant, beneficiary and issuing_bank are required")
        if not isinstance(amount, Money) or not amount.is_positive:
            raise TradeError("credit amount must be a positive Money")
        if not (0 <= tolerance_pct <= 100):
            raise TradeError("tolerance_pct must be in [0,100]")
        if latest_shipment_date > expiry_date:
            raise TradeError("latest shipment date cannot be after expiry date")
        if not required_documents:
            raise TradeError("at least one required document must be specified")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = LcDrafted(
            aggregate_id=agg_id, correlation_id=correlation_id,
            applicant=applicant, beneficiary=beneficiary, issuing_bank=issuing_bank,
            amount=amount.to_dict(), tolerance_pct=tolerance_pct,
            expiry_date=expiry_date.isoformat(),
            latest_shipment_date=latest_shipment_date.isoformat(),
            presentation_period_days=presentation_period_days,
            required_documents=list(required_documents),
            allow_partial_shipment=allow_partial_shipment,
            incoterm=incoterm, description=description)
        lc = cls(aggregate_id=agg_id)
        lc.apply(evt)
        return lc, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "LetterOfCredit":
        lc = cls(aggregate_id=aggregate_id)
        for e in events:
            lc.apply(e)
        return lc

    # -- commands ----------------------------------------------------------------

    def issue(self, *, correlation_id: str) -> LcIssued:
        if self.state != LcState.DRAFT:
            raise TradeError(f"can only issue a DRAFT credit (state={self.state.value})")
        evt = LcIssued(aggregate_id=self.aggregate_id, correlation_id=correlation_id)
        self.apply(evt)
        return evt

    def present_documents(self, *, presentation: Presentation,
                          correlation_id: str) -> DocumentsPresented:
        if self.state != LcState.ISSUED:
            raise TradeError(f"documents can only be presented against an ISSUED credit "
                             f"(state={self.state.value})")
        if presentation.drawn_amount.currency != self.amount.currency:
            # still recorded; examination will flag it, but reject nonsensical input
            pass
        evt = DocumentsPresented(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id,
            presentation_date=presentation.presentation_date.isoformat(),
            shipment_date=presentation.shipment_date.isoformat(),
            drawn_amount=presentation.drawn_amount.to_dict(),
            documents=[d.to_dict() for d in presentation.documents],
            partial_shipment=presentation.partial_shipment)
        self.apply(evt)
        return evt

    def examine(self, *, examination_date: date, correlation_id: str) -> LcExamined:
        if self.state != LcState.DOCS_PRESENTED:
            raise TradeError(f"can only examine after documents are presented "
                             f"(state={self.state.value})")
        result = examine_presentation(self._credit_terms(), self.presentation)
        evt = LcExamined(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id,
            compliant=result.compliant,
            discrepancies=[d.to_dict() for d in result.discrepancies],
            examination_date=examination_date.isoformat())
        self.apply(evt)
        return evt

    def propose_payment(self, *, runbook_id: str, correlation_id: str) -> LcPaymentProposed:
        """Compliant credit -> PROPOSE payment to the beneficiary. Never pays here."""
        if self.state != LcState.EXAMINED_COMPLIANT:
            raise TradeError("payment can only be proposed for a COMPLIANT presentation")
        evt = LcPaymentProposed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id,
            runbook_id=runbook_id, amount=self.drawn_amount.to_dict())
        self.apply(evt)
        return evt

    def reject(self, *, correlation_id: str) -> LcRejected:
        if self.state != LcState.EXAMINED_DISCREPANT:
            raise TradeError("only a DISCREPANT presentation can be rejected")
        evt = LcRejected(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                         discrepancies=list(self.discrepancies))
        self.apply(evt)
        return evt

    def cancel(self, *, reason: str, correlation_id: str) -> LcCancelled:
        if self.state not in (LcState.DRAFT, LcState.ISSUED):
            raise TradeError(f"can only cancel before presentation (state={self.state.value})")
        evt = LcCancelled(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                          reason=reason)
        self.apply(evt)
        return evt

    # -- application -------------------------------------------------------------

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise TradeError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_LcDrafted(self, e: LcDrafted) -> None:
        self.state = LcState.DRAFT
        self.applicant = e.applicant
        self.beneficiary = e.beneficiary
        self.issuing_bank = e.issuing_bank
        self.amount = Money.from_dict(e.amount)
        self.tolerance_pct = e.tolerance_pct
        self.expiry_date = date.fromisoformat(e.expiry_date)
        self.latest_shipment_date = date.fromisoformat(e.latest_shipment_date)
        self.presentation_period_days = e.presentation_period_days
        self.required_documents = tuple(e.required_documents)
        self.allow_partial_shipment = e.allow_partial_shipment
        self.incoterm = e.incoterm
        self.description = e.description

    def _apply_LcIssued(self, e: LcIssued) -> None:
        self.state = LcState.ISSUED

    def _apply_DocumentsPresented(self, e: DocumentsPresented) -> None:
        self.state = LcState.DOCS_PRESENTED
        self.drawn_amount = Money.from_dict(e.drawn_amount)
        self.presentation = Presentation(
            presentation_date=date.fromisoformat(e.presentation_date),
            shipment_date=date.fromisoformat(e.shipment_date),
            drawn_amount=self.drawn_amount,
            documents=tuple(PresentedDocument(
                doc_type=d["docType"], reference=d.get("reference", ""),
                issued=d.get("issued", True)) for d in e.documents),
            partial_shipment=e.partial_shipment)

    def _apply_LcExamined(self, e: LcExamined) -> None:
        self.discrepancies = tuple(e.discrepancies)
        self.state = LcState.EXAMINED_COMPLIANT if e.compliant else LcState.EXAMINED_DISCREPANT

    def _apply_LcPaymentProposed(self, e: LcPaymentProposed) -> None:
        self.state = LcState.PAYMENT_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_LcRejected(self, e: LcRejected) -> None:
        self.state = LcState.REJECTED

    def _apply_LcCancelled(self, e: LcCancelled) -> None:
        self.state = LcState.CANCELLED

    # -- helpers -----------------------------------------------------------------

    def _credit_terms(self) -> CreditTerms:
        return CreditTerms(
            amount=self.amount, tolerance_pct=self.tolerance_pct,
            expiry_date=self.expiry_date, latest_shipment_date=self.latest_shipment_date,
            required_documents=self.required_documents,
            allow_partial_shipment=self.allow_partial_shipment,
            presentation_period_days=self.presentation_period_days)

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id, "state": self.state.value,
            "applicant": self.applicant, "beneficiary": self.beneficiary,
            "issuingBank": self.issuing_bank,
            "amount": self.amount.to_dict() if self.amount else None,
            "tolerancePct": self.tolerance_pct,
            "expiryDate": self.expiry_date.isoformat() if self.expiry_date else None,
            "latestShipmentDate": (self.latest_shipment_date.isoformat()
                                   if self.latest_shipment_date else None),
            "presentationPeriodDays": self.presentation_period_days,
            "requiredDocuments": list(self.required_documents),
            "allowPartialShipment": self.allow_partial_shipment,
            "incoterm": self.incoterm, "description": self.description,
            "drawnAmount": self.drawn_amount.to_dict() if self.drawn_amount else None,
            "discrepancies": list(self.discrepancies),
            "runbookId": self.runbook_id, "version": self.version,
        }


# --------------------------------------------------------------------------- Invoice

@dataclass
class Invoice:
    aggregate_id: str
    state: InvoiceState = InvoiceState.REGISTERED
    seller: str = ""
    debtor: str = ""
    face_amount: Optional[Money] = None
    issue_date: Optional[date] = None
    due_date: Optional[date] = None
    program: str = "receivables"
    quote: Dict[str, Any] = field(default_factory=dict)
    runbook_id: str = ""
    version: int = 0

    _PROGRAMS = ("receivables", "supply_chain")

    @classmethod
    def register(cls, *, seller: str, debtor: str, face_amount: Money, issue_date: date,
                 due_date: date, program: str = "receivables", correlation_id: str,
                 aggregate_id: Optional[str] = None) -> "Tuple[Invoice, InvoiceRegistered]":
        if not seller or not debtor:
            raise TradeError("seller and debtor are required")
        if seller == debtor:
            raise TradeError("seller and debtor must differ")
        if not isinstance(face_amount, Money) or not face_amount.is_positive:
            raise TradeError("face amount must be a positive Money")
        if due_date < issue_date:
            raise TradeError("due date cannot precede issue date")
        if program not in cls._PROGRAMS:
            raise TradeError(f"invalid program: {program!r} (allowed: {cls._PROGRAMS})")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = InvoiceRegistered(
            aggregate_id=agg_id, correlation_id=correlation_id, seller=seller, debtor=debtor,
            face_amount=face_amount.to_dict(), issue_date=issue_date.isoformat(),
            due_date=due_date.isoformat(), program=program)
        inv = cls(aggregate_id=agg_id)
        inv.apply(evt)
        return inv, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Invoice":
        inv = cls(aggregate_id=aggregate_id)
        for e in events:
            inv.apply(e)
        return inv

    # -- commands ----------------------------------------------------------------

    def verify(self, *, correlation_id: str) -> InvoiceVerified:
        if self.state != InvoiceState.REGISTERED:
            raise TradeError(f"only a REGISTERED invoice can be verified (state={self.state.value})")
        evt = InvoiceVerified(aggregate_id=self.aggregate_id, correlation_id=correlation_id)
        self.apply(evt)
        return evt

    def propose_finance(self, *, as_of: date, advance_rate_bps: int, discount_rate_bps: int,
                        runbook_id: str, day_count: int = 360,
                        correlation_id: str) -> InvoiceFinanceProposed:
        """Verified, in-date invoice -> PROPOSE an advance. Never disburses here."""
        if self.state != InvoiceState.VERIFIED:
            raise TradeError("invoice must be VERIFIED before financing")
        if as_of > self.due_date:
            raise TradeError("cannot finance an invoice that is already past due")
        days = day_span(as_of, self.due_date)
        try:
            quote = compute_advance(
                face=self.face_amount, advance_rate_bps=advance_rate_bps,
                discount_rate_bps=discount_rate_bps, days=days, day_count=day_count)
        except FinanceError as exc:
            raise TradeError(str(exc)) from exc
        evt = InvoiceFinanceProposed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id,
            runbook_id=runbook_id, quote=quote.to_dict())
        self.apply(evt)
        return evt

    def propose_settlement(self, *, runbook_id: str,
                           correlation_id: str) -> InvoiceSettlementProposed:
        """Financed invoice -> PROPOSE debtor settlement at maturity. Never settles here."""
        if self.state != InvoiceState.FINANCE_PROPOSED:
            raise TradeError("settlement can only be proposed after financing is proposed")
        evt = InvoiceSettlementProposed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, runbook_id=runbook_id)
        self.apply(evt)
        return evt

    def dispute(self, *, reason: str, correlation_id: str) -> InvoiceDisputed:
        if self.state in (InvoiceState.SETTLEMENT_PROPOSED, InvoiceState.WRITTEN_OFF,
                          InvoiceState.DISPUTED):
            raise TradeError(f"cannot dispute in state {self.state.value}")
        evt = InvoiceDisputed(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                              reason=reason)
        self.apply(evt)
        return evt

    def write_off(self, *, reason: str, correlation_id: str) -> InvoiceWrittenOff:
        if self.state == InvoiceState.WRITTEN_OFF:
            raise TradeError("invoice already written off")
        if self.state == InvoiceState.SETTLEMENT_PROPOSED:
            raise TradeError("cannot write off an invoice pending settlement")
        evt = InvoiceWrittenOff(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                reason=reason)
        self.apply(evt)
        return evt

    # -- application -------------------------------------------------------------

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise TradeError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_InvoiceRegistered(self, e: InvoiceRegistered) -> None:
        self.state = InvoiceState.REGISTERED
        self.seller = e.seller
        self.debtor = e.debtor
        self.face_amount = Money.from_dict(e.face_amount)
        self.issue_date = date.fromisoformat(e.issue_date)
        self.due_date = date.fromisoformat(e.due_date)
        self.program = e.program

    def _apply_InvoiceVerified(self, e: InvoiceVerified) -> None:
        self.state = InvoiceState.VERIFIED

    def _apply_InvoiceFinanceProposed(self, e: InvoiceFinanceProposed) -> None:
        self.state = InvoiceState.FINANCE_PROPOSED
        self.quote = dict(e.quote)
        self.runbook_id = e.runbook_id

    def _apply_InvoiceSettlementProposed(self, e: InvoiceSettlementProposed) -> None:
        self.state = InvoiceState.SETTLEMENT_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_InvoiceDisputed(self, e: InvoiceDisputed) -> None:
        self.state = InvoiceState.DISPUTED

    def _apply_InvoiceWrittenOff(self, e: InvoiceWrittenOff) -> None:
        self.state = InvoiceState.WRITTEN_OFF

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id, "state": self.state.value,
            "seller": self.seller, "debtor": self.debtor,
            "faceAmount": self.face_amount.to_dict() if self.face_amount else None,
            "issueDate": self.issue_date.isoformat() if self.issue_date else None,
            "dueDate": self.due_date.isoformat() if self.due_date else None,
            "program": self.program, "quote": self.quote or None,
            "runbookId": self.runbook_id, "version": self.version,
        }


# --------------------------------------------------------------------------- CounterpartyProfile

@dataclass
class CounterpartyProfile:
    aggregate_id: str
    state: CounterpartyState = CounterpartyState.ACTIVE
    name: str = ""
    country: str = ""
    kore_id: str = ""
    features: Dict[str, Any] = field(default_factory=dict)
    score: Optional[int] = None
    band: str = ""
    assessment: Dict[str, Any] = field(default_factory=dict)
    limit: Optional[Money] = None
    exposure: Optional[Money] = None
    version: int = 0

    @classmethod
    def register(cls, *, name: str, country: str, kore_id: str = "", correlation_id: str,
                 aggregate_id: Optional[str] = None) -> "Tuple[CounterpartyProfile, CounterpartyRegistered]":
        if not name or not country:
            raise TradeError("name and country are required")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = CounterpartyRegistered(aggregate_id=agg_id, correlation_id=correlation_id,
                                     name=name, country=country, kore_id=kore_id)
        cp = cls(aggregate_id=agg_id)
        cp.apply(evt)
        return cp, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "CounterpartyProfile":
        cp = cls(aggregate_id=aggregate_id)
        for e in events:
            cp.apply(e)
        return cp

    # -- commands ----------------------------------------------------------------

    def assess(self, *, features: Mapping[str, Any], correlation_id: str) -> CounterpartyAssessed:
        try:
            result = score_counterparty(features)
        except RiskError as exc:
            raise TradeError(str(exc)) from exc
        evt = CounterpartyAssessed(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id,
            features=dict(features), score=result.score, band=result.band,
            assessment=result.to_dict())
        self.apply(evt)
        return evt

    def set_limit(self, *, limit: Money, correlation_id: str) -> CounterpartyLimitSet:
        if not isinstance(limit, Money) or limit.is_negative:
            raise TradeError("limit must be a non-negative Money")
        evt = CounterpartyLimitSet(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                   limit=limit.to_dict())
        self.apply(evt)
        return evt

    def set_exposure(self, *, exposure: Money, correlation_id: str) -> CounterpartyExposureSet:
        if not isinstance(exposure, Money) or exposure.is_negative:
            raise TradeError("exposure must be a non-negative Money")
        if self.limit is not None and exposure.currency != self.limit.currency:
            raise TradeError(f"exposure currency {exposure.currency} != limit currency "
                             f"{self.limit.currency}")
        evt = CounterpartyExposureSet(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                      exposure=exposure.to_dict())
        self.apply(evt)
        return evt

    def suspend(self, *, reason: str, correlation_id: str) -> CounterpartySuspended:
        if self.state == CounterpartyState.SUSPENDED:
            raise TradeError("counterparty already suspended")
        evt = CounterpartySuspended(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                    reason=reason)
        self.apply(evt)
        return evt

    def reactivate(self, *, correlation_id: str) -> CounterpartyReactivated:
        if self.state != CounterpartyState.SUSPENDED:
            raise TradeError("only a SUSPENDED counterparty can be reactivated")
        evt = CounterpartyReactivated(aggregate_id=self.aggregate_id, correlation_id=correlation_id)
        self.apply(evt)
        return evt

    # -- application -------------------------------------------------------------

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise TradeError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_CounterpartyRegistered(self, e: CounterpartyRegistered) -> None:
        self.state = CounterpartyState.ACTIVE
        self.name = e.name
        self.country = e.country
        self.kore_id = e.kore_id

    def _apply_CounterpartyAssessed(self, e: CounterpartyAssessed) -> None:
        self.features = dict(e.features)
        self.score = e.score
        self.band = e.band
        self.assessment = dict(e.assessment)

    def _apply_CounterpartyLimitSet(self, e: CounterpartyLimitSet) -> None:
        self.limit = Money.from_dict(e.limit)

    def _apply_CounterpartyExposureSet(self, e: CounterpartyExposureSet) -> None:
        self.exposure = Money.from_dict(e.exposure)

    def _apply_CounterpartySuspended(self, e: CounterpartySuspended) -> None:
        self.state = CounterpartyState.SUSPENDED

    def _apply_CounterpartyReactivated(self, e: CounterpartyReactivated) -> None:
        self.state = CounterpartyState.ACTIVE

    # -- helpers -----------------------------------------------------------------

    @property
    def over_limit(self) -> Optional[bool]:
        if self.limit is None or self.exposure is None:
            return None
        return self.exposure.amount > self.limit.amount

    def limit_utilisation(self) -> Optional[str]:
        if self.limit is None or self.exposure is None or self.limit.is_zero:
            return None
        pct = (self.exposure.amount / self.limit.amount) * 100
        return f"{pct.quantize(_PCT_QUANTUM)}%"

    def snapshot(self) -> Dict[str, Any]:
        return {
            "aggregateId": self.aggregate_id, "state": self.state.value,
            "name": self.name, "country": self.country, "koreId": self.kore_id,
            "score": self.score, "band": self.band, "assessment": self.assessment or None,
            "limit": self.limit.to_dict() if self.limit else None,
            "exposure": self.exposure.to_dict() if self.exposure else None,
            "overLimit": self.over_limit, "limitUtilisation": self.limit_utilisation(),
            "version": self.version,
        }


from decimal import Decimal as _Decimal  # noqa: E402

_PCT_QUANTUM = _Decimal("0.01")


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
