"""KoreTax domain — event-sourced tax calculation & withholding, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``TaxRegime`` — a jurisdiction's tax rate catalogue (VAT / GST / WHT).
    Lifecycle DRAFT -> ACTIVE -> RETIRED. Rates are added while DRAFT; ``compute``
    applies a rate to a base using the real tax engine (read-only).

  * ``TaxAssessment`` — the tax assessed on a document. Lifecycle DRAFT ->
    ASSESSED -> FILING_PROPOSED (gated) -> FILED. Lines are added while DRAFT;
    ``assess`` freezes the total tax. Filing (remitting to the authority) NEVER
    happens here — an assessed set reaches FILING_PROPOSED and STOPS.

  * ``WithholdingCertificate`` — a withholding-tax certificate splitting a gross
    into withheld tax + net payable. Lifecycle DRAFT -> ISSUED ->
    REMITTANCE_PROPOSED (gated) -> REMITTED. Remittance NEVER happens here.

Money is exact ``Money``; tax math is exact-decimal. Invalid transitions RAISE
(``TaxDomainError``). Nothing moves value; every filing / remittance is gated.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from money import Money
from tax import TaxError, tax_from_gross, tax_on_net, withholding

__all__ = [
    "TaxDomainError",
    "RegimeState",
    "AssessmentState",
    "CertificateState",
    "TaxKind",
    "DomainEvent",
    "RegimeCreated",
    "RateAdded",
    "RegimeActivated",
    "RegimeRetired",
    "AssessmentCreated",
    "TaxLineAdded",
    "AssessmentAssessed",
    "FilingProposed",
    "AssessmentFiled",
    "CertificateCreated",
    "CertificateIssued",
    "RemittanceProposed",
    "CertificateRemitted",
    "TaxRegime",
    "TaxAssessment",
    "WithholdingCertificate",
]

SOURCE = "koretax"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TaxDomainError(Exception):
    """Raised on any invalid tax-domain transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class TaxKind(str, enum.Enum):
    VAT = "vat"
    GST = "gst"
    WHT = "wht"
    SALES = "sales"


class RegimeState(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    RETIRED = "retired"


class AssessmentState(str, enum.Enum):
    DRAFT = "draft"
    ASSESSED = "assessed"
    FILING_PROPOSED = "filing_proposed"  # gated
    FILED = "filed"


class CertificateState(str, enum.Enum):
    DRAFT = "draft"
    ISSUED = "issued"
    REMITTANCE_PROPOSED = "remittance_proposed"  # gated
    REMITTED = "remitted"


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
        snake = "".join(
            ("_" + c.lower()) if c.isupper() else c for c in name
        ).lstrip("_")
        return f"korenet.tax.{snake}.v1"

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


# -- TaxRegime events


@dataclass(frozen=True)
class RegimeCreated(DomainEvent):
    jurisdiction: str = ""
    name: str = ""
    currency: str = ""


@dataclass(frozen=True)
class RateAdded(DomainEvent):
    code: str = ""
    kind: str = "vat"
    rate: str = "0"


@dataclass(frozen=True)
class RegimeActivated(DomainEvent):
    pass


@dataclass(frozen=True)
class RegimeRetired(DomainEvent):
    reason: str = ""


# -- TaxAssessment events


@dataclass(frozen=True)
class AssessmentCreated(DomainEvent):
    reference: str = ""
    currency: str = ""


@dataclass(frozen=True)
class TaxLineAdded(DomainEvent):
    code: str = ""
    base: Dict[str, Any] = field(default_factory=dict)
    tax: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AssessmentAssessed(DomainEvent):
    total_base: Dict[str, Any] = field(default_factory=dict)
    total_tax: Dict[str, Any] = field(default_factory=dict)
    count: int = 0


@dataclass(frozen=True)
class FilingProposed(DomainEvent):
    runbook_id: str = ""
    total_tax: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AssessmentFiled(DomainEvent):
    filing_reference: str = ""


# -- WithholdingCertificate events


@dataclass(frozen=True)
class CertificateCreated(DomainEvent):
    payee: str = ""
    currency: str = ""
    gross: Dict[str, Any] = field(default_factory=dict)
    rate: str = "0"
    withheld: Dict[str, Any] = field(default_factory=dict)
    payable: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CertificateIssued(DomainEvent):
    certificate_number: str = ""


@dataclass(frozen=True)
class RemittanceProposed(DomainEvent):
    runbook_id: str = ""
    withheld: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CertificateRemitted(DomainEvent):
    remittance_reference: str = ""


# --------------------------------------------------------------------------- TaxRegime


@dataclass
class TaxRegime:
    aggregate_id: str
    state: RegimeState = RegimeState.DRAFT
    jurisdiction: str = ""
    name: str = ""
    currency: str = ""
    rates: Dict[str, Dict[str, str]] = field(default_factory=dict)
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        jurisdiction: str,
        name: str,
        currency: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[TaxRegime, RegimeCreated]":
        if not jurisdiction or not name:
            raise TaxDomainError("jurisdiction and name are required")
        try:
            Money.zero(currency)
        except Exception as exc:
            raise TaxDomainError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = RegimeCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            jurisdiction=jurisdiction.upper(),
            name=name,
            currency=currency.upper(),
        )
        r = cls(aggregate_id=agg_id)
        r.apply(evt)
        return r, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "TaxRegime":
        r = cls(aggregate_id=aggregate_id)
        for e in events:
            r.apply(e)
        return r

    def add_rate(
        self, *, code: str, kind: str, rate: str, correlation_id: str
    ) -> RateAdded:
        if self.state != RegimeState.DRAFT:
            raise TaxDomainError("rates can only be added to a DRAFT regime")
        if not code:
            raise TaxDomainError("rate code is required")
        if code in self.rates:
            raise TaxDomainError(f"rate {code} already exists")
        try:
            tk = TaxKind(kind)
        except ValueError as exc:
            raise TaxDomainError(f"unknown tax kind: {kind}") from exc
        try:
            r = Decimal(str(rate))
        except Exception as exc:
            raise TaxDomainError(f"invalid rate: {rate!r}") from exc
        if r < 0:
            raise TaxDomainError("rate must be non-negative")
        evt = RateAdded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            code=code,
            kind=tk.value,
            rate=str(rate),
        )
        self.apply(evt)
        return evt

    def activate(self, *, correlation_id: str) -> RegimeActivated:
        if self.state != RegimeState.DRAFT:
            raise TaxDomainError("only a DRAFT regime can be activated")
        if not self.rates:
            raise TaxDomainError("cannot activate an empty regime")
        evt = RegimeActivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def retire(self, *, reason: str = "", correlation_id: str) -> RegimeRetired:
        if self.state != RegimeState.ACTIVE:
            raise TaxDomainError("only an ACTIVE regime can be retired")
        evt = RegimeRetired(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def compute(self, code: str, base: Money, mode: str = "net") -> Dict[str, Any]:
        """Read-only tax computation for a rate against a base amount."""
        if code not in self.rates:
            raise TaxDomainError(f"unknown rate: {code}")
        if not isinstance(base, Money) or base.currency != self.currency:
            raise TaxDomainError("base currency must match regime currency")
        rate = self.rates[code]["rate"]
        try:
            if mode == "gross":
                return tax_from_gross(base, rate)
            if mode == "net":
                tax = tax_on_net(base, rate)
                return {
                    "net": base.to_dict(),
                    "tax": tax.to_dict(),
                    "gross": base.add(tax).to_dict(),
                }
            raise TaxDomainError("mode must be 'net' or 'gross'")
        except TaxError as exc:
            raise TaxDomainError(str(exc)) from exc

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise TaxDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_RegimeCreated(self, e: RegimeCreated) -> None:
        self.state = RegimeState.DRAFT
        self.jurisdiction = e.jurisdiction
        self.name = e.name
        self.currency = e.currency

    def _apply_RateAdded(self, e: RateAdded) -> None:
        self.rates[e.code] = {"kind": e.kind, "rate": e.rate}

    def _apply_RegimeActivated(self, e: RegimeActivated) -> None:
        self.state = RegimeState.ACTIVE

    def _apply_RegimeRetired(self, e: RegimeRetired) -> None:
        self.state = RegimeState.RETIRED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "regimeId": self.aggregate_id,
            "state": self.state.value,
            "jurisdiction": self.jurisdiction,
            "name": self.name,
            "currency": self.currency,
            "rateCount": len(self.rates),
            "rates": {
                code: {"kind": r["kind"], "rate": r["rate"]}
                for code, r in self.rates.items()
            },
            "version": self.version,
        }


# --------------------------------------------------------------------------- TaxAssessment


@dataclass
class TaxAssessment:
    aggregate_id: str
    state: AssessmentState = AssessmentState.DRAFT
    reference: str = ""
    currency: str = ""
    lines: List[Dict[str, Any]] = field(default_factory=list)
    total_base: Optional[Money] = None
    total_tax: Optional[Money] = None
    filing_reference: str = ""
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
    ) -> "Tuple[TaxAssessment, AssessmentCreated]":
        if not reference:
            raise TaxDomainError("reference is required")
        try:
            Money.zero(currency)
        except Exception as exc:
            raise TaxDomainError(str(exc)) from exc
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
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "TaxAssessment":
        a = cls(aggregate_id=aggregate_id)
        for e in events:
            a.apply(e)
        return a

    def add_line(
        self, *, code: str, base: Money, tax: Money, correlation_id: str
    ) -> TaxLineAdded:
        if self.state != AssessmentState.DRAFT:
            raise TaxDomainError("lines can only be added to a DRAFT assessment")
        if not code:
            raise TaxDomainError("line code is required")
        for m, name in ((base, "base"), (tax, "tax")):
            if not isinstance(m, Money) or m.currency != self.currency:
                raise TaxDomainError(f"{name} currency must match assessment currency")
            if m.is_negative:
                raise TaxDomainError(f"{name} must be non-negative")
        evt = TaxLineAdded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            code=code,
            base=base.to_dict(),
            tax=tax.to_dict(),
        )
        self.apply(evt)
        return evt

    def assess(self, *, correlation_id: str) -> AssessmentAssessed:
        if self.state != AssessmentState.DRAFT:
            raise TaxDomainError("only a DRAFT assessment can be assessed")
        if not self.lines:
            raise TaxDomainError("cannot assess with no lines")
        total_base = Money.zero(self.currency)
        total_tax = Money.zero(self.currency)
        for ln in self.lines:
            total_base = total_base.add(Money.from_dict(ln["base"]))
            total_tax = total_tax.add(Money.from_dict(ln["tax"]))
        evt = AssessmentAssessed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            total_base=total_base.to_dict(),
            total_tax=total_tax.to_dict(),
            count=len(self.lines),
        )
        self.apply(evt)
        return evt

    def propose_filing(
        self, *, runbook_id: str, correlation_id: str
    ) -> FilingProposed:
        """Assessed set -> PROPOSE the filing/remittance. Never files here."""
        if self.state != AssessmentState.ASSESSED:
            raise TaxDomainError("filing can only be proposed for an ASSESSED set")
        evt = FilingProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            total_tax=self.total_tax.to_dict(),  # type: ignore[union-attr]
        )
        self.apply(evt)
        return evt

    def mark_filed(
        self, *, filing_reference: str, correlation_id: str
    ) -> AssessmentFiled:
        if self.state != AssessmentState.FILING_PROPOSED:
            raise TaxDomainError("only a filing-proposed assessment can be filed")
        if not filing_reference:
            raise TaxDomainError("filing_reference is required")
        evt = AssessmentFiled(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            filing_reference=filing_reference,
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise TaxDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_AssessmentCreated(self, e: AssessmentCreated) -> None:
        self.state = AssessmentState.DRAFT
        self.reference = e.reference
        self.currency = e.currency

    def _apply_TaxLineAdded(self, e: TaxLineAdded) -> None:
        self.lines.append({"code": e.code, "base": e.base, "tax": e.tax})

    def _apply_AssessmentAssessed(self, e: AssessmentAssessed) -> None:
        self.state = AssessmentState.ASSESSED
        self.total_base = Money.from_dict(e.total_base)
        self.total_tax = Money.from_dict(e.total_tax)

    def _apply_FilingProposed(self, e: FilingProposed) -> None:
        self.state = AssessmentState.FILING_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_AssessmentFiled(self, e: AssessmentFiled) -> None:
        self.state = AssessmentState.FILED
        self.filing_reference = e.filing_reference

    def snapshot(self) -> Dict[str, Any]:
        return {
            "assessmentId": self.aggregate_id,
            "state": self.state.value,
            "reference": self.reference,
            "currency": self.currency,
            "lines": [
                {"code": ln["code"], "base": ln["base"], "tax": ln["tax"]}
                for ln in self.lines
            ],
            "totalBase": self.total_base.to_dict() if self.total_base else None,
            "totalTax": self.total_tax.to_dict() if self.total_tax else None,
            "filingReference": self.filing_reference,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- WithholdingCertificate


@dataclass
class WithholdingCertificate:
    aggregate_id: str
    state: CertificateState = CertificateState.DRAFT
    payee: str = ""
    currency: str = ""
    gross: Optional[Money] = None
    rate: str = "0"
    withheld: Optional[Money] = None
    payable: Optional[Money] = None
    certificate_number: str = ""
    remittance_reference: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        payee: str,
        gross: Money,
        rate: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[WithholdingCertificate, CertificateCreated]":
        if not payee:
            raise TaxDomainError("payee is required")
        if not isinstance(gross, Money) or not gross.is_positive:
            raise TaxDomainError("gross must be a positive Money")
        try:
            split = withholding(gross, rate)
        except TaxError as exc:
            raise TaxDomainError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = CertificateCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            payee=payee,
            currency=gross.currency,
            gross=gross.to_dict(),
            rate=str(rate),
            withheld=split["withheld"],
            payable=split["payable"],
        )
        c = cls(aggregate_id=agg_id)
        c.apply(evt)
        return c, evt

    @classmethod
    def rehydrate(
        cls, aggregate_id: str, events: List[DomainEvent]
    ) -> "WithholdingCertificate":
        c = cls(aggregate_id=aggregate_id)
        for e in events:
            c.apply(e)
        return c

    def issue(
        self, *, certificate_number: str, correlation_id: str
    ) -> CertificateIssued:
        if self.state != CertificateState.DRAFT:
            raise TaxDomainError("only a DRAFT certificate can be issued")
        if not certificate_number:
            raise TaxDomainError("certificate_number is required")
        evt = CertificateIssued(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            certificate_number=certificate_number,
        )
        self.apply(evt)
        return evt

    def propose_remittance(
        self, *, runbook_id: str, correlation_id: str
    ) -> RemittanceProposed:
        """Issued certificate -> PROPOSE the remittance. Never remits here."""
        if self.state != CertificateState.ISSUED:
            raise TaxDomainError("remittance can only be proposed for an ISSUED cert")
        evt = RemittanceProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            withheld=self.withheld.to_dict(),  # type: ignore[union-attr]
        )
        self.apply(evt)
        return evt

    def mark_remitted(
        self, *, remittance_reference: str, correlation_id: str
    ) -> CertificateRemitted:
        if self.state != CertificateState.REMITTANCE_PROPOSED:
            raise TaxDomainError("only a remittance-proposed cert can be remitted")
        if not remittance_reference:
            raise TaxDomainError("remittance_reference is required")
        evt = CertificateRemitted(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            remittance_reference=remittance_reference,
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise TaxDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_CertificateCreated(self, e: CertificateCreated) -> None:
        self.state = CertificateState.DRAFT
        self.payee = e.payee
        self.currency = e.currency
        self.gross = Money.from_dict(e.gross)
        self.rate = e.rate
        self.withheld = Money.from_dict(e.withheld)
        self.payable = Money.from_dict(e.payable)

    def _apply_CertificateIssued(self, e: CertificateIssued) -> None:
        self.state = CertificateState.ISSUED
        self.certificate_number = e.certificate_number

    def _apply_RemittanceProposed(self, e: RemittanceProposed) -> None:
        self.state = CertificateState.REMITTANCE_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_CertificateRemitted(self, e: CertificateRemitted) -> None:
        self.state = CertificateState.REMITTED
        self.remittance_reference = e.remittance_reference

    def snapshot(self) -> Dict[str, Any]:
        return {
            "certificateId": self.aggregate_id,
            "state": self.state.value,
            "payee": self.payee,
            "currency": self.currency,
            "gross": self.gross.to_dict() if self.gross else None,
            "rate": self.rate,
            "withheld": self.withheld.to_dict() if self.withheld else None,
            "payable": self.payable.to_dict() if self.payable else None,
            "certificateNumber": self.certificate_number,
            "remittanceReference": self.remittance_reference,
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
