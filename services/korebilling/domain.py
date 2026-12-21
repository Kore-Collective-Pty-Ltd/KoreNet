"""KoreBilling domain — event-sourced billing & invoicing, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``Subscription`` — a recurring plan subscription. Lifecycle TRIAL -> ACTIVE
    <-> PAST_DUE, terminal CANCELLED. ``period_charge`` previews the recurring
    net/discount/tax/total from the real billing math (read-only).

  * ``Invoice`` — the core billing document. Lifecycle DRAFT -> ISSUED ->
    CHARGE_PROPOSED (gated) -> PAID, with VOID reachable before charge. Lines are
    added while DRAFT; ``issue`` freezes subtotal, discount, tax and total using
    the real billing math. Charging NEVER happens here — an issued invoice
    reaches CHARGE_PROPOSED and STOPS; the collection is a gated runbook.

  * ``CreditNote`` — a credit raised against an invoice. Lifecycle DRAFT ->
    ISSUED -> REFUND_PROPOSED (gated) -> APPLIED. Refund payout NEVER happens
    here — it is a gated runbook.

Money is exact ``Money``; billing math is exact-decimal. Invalid transitions
RAISE (``BillingDomainError``). Nothing moves value; every payout is proposed and gated.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from billing import BillingError, apply_discount, line_total, sum_money, tax_amount
from money import Money

__all__ = [
    "BillingDomainError",
    "SubscriptionState",
    "InvoiceState",
    "CreditNoteState",
    "DomainEvent",
    "SubscriptionCreated",
    "SubscriptionActivated",
    "SubscriptionQuantityChanged",
    "SubscriptionSuspended",
    "SubscriptionReactivated",
    "SubscriptionCancelled",
    "InvoiceCreated",
    "LineAdded",
    "InvoiceIssued",
    "ChargeProposed",
    "InvoicePaid",
    "InvoiceVoided",
    "CreditNoteCreated",
    "CreditNoteIssued",
    "RefundProposed",
    "CreditNoteApplied",
    "Subscription",
    "Invoice",
    "CreditNote",
]

SOURCE = "korebilling"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class BillingDomainError(Exception):
    """Raised on any invalid billing transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class SubscriptionState(str, enum.Enum):
    TRIAL = "trial"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELLED = "cancelled"


class InvoiceState(str, enum.Enum):
    DRAFT = "draft"
    ISSUED = "issued"
    CHARGE_PROPOSED = "charge_proposed"  # gated
    PAID = "paid"
    VOID = "void"


class CreditNoteState(str, enum.Enum):
    DRAFT = "draft"
    ISSUED = "issued"
    REFUND_PROPOSED = "refund_proposed"  # gated
    APPLIED = "applied"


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
        return f"korenet.billing.{snake}.v1"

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


# -- Subscription events


@dataclass(frozen=True)
class SubscriptionCreated(DomainEvent):
    customer_id: str = ""
    plan_id: str = ""
    unit_price: Dict[str, Any] = field(default_factory=dict)
    quantity: int = 1
    period_days: int = 30
    tax_rate: str = "0"
    discount_rate: str = "0"
    trial: bool = False


@dataclass(frozen=True)
class SubscriptionActivated(DomainEvent):
    pass


@dataclass(frozen=True)
class SubscriptionQuantityChanged(DomainEvent):
    quantity: int = 1


@dataclass(frozen=True)
class SubscriptionSuspended(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class SubscriptionReactivated(DomainEvent):
    pass


@dataclass(frozen=True)
class SubscriptionCancelled(DomainEvent):
    reason: str = ""


# -- Invoice events


@dataclass(frozen=True)
class InvoiceCreated(DomainEvent):
    customer_id: str = ""
    currency: str = ""
    tax_rate: str = "0"
    discount_rate: str = "0"


@dataclass(frozen=True)
class LineAdded(DomainEvent):
    description: str = ""
    unit_price: Dict[str, Any] = field(default_factory=dict)
    quantity: str = "0"
    net: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class InvoiceIssued(DomainEvent):
    subtotal: Dict[str, Any] = field(default_factory=dict)
    discount: Dict[str, Any] = field(default_factory=dict)
    taxable: Dict[str, Any] = field(default_factory=dict)
    tax: Dict[str, Any] = field(default_factory=dict)
    total: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChargeProposed(DomainEvent):
    runbook_id: str = ""
    total: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class InvoicePaid(DomainEvent):
    payment_reference: str = ""


@dataclass(frozen=True)
class InvoiceVoided(DomainEvent):
    reason: str = ""


# -- CreditNote events


@dataclass(frozen=True)
class CreditNoteCreated(DomainEvent):
    invoice_id: str = ""
    currency: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)
    reason: str = ""


@dataclass(frozen=True)
class CreditNoteIssued(DomainEvent):
    pass


@dataclass(frozen=True)
class RefundProposed(DomainEvent):
    runbook_id: str = ""
    amount: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CreditNoteApplied(DomainEvent):
    pass


# --------------------------------------------------------------------------- Subscription


@dataclass
class Subscription:
    aggregate_id: str
    state: SubscriptionState = SubscriptionState.ACTIVE
    customer_id: str = ""
    plan_id: str = ""
    unit_price: Optional[Money] = None
    quantity: int = 1
    period_days: int = 30
    tax_rate: str = "0"
    discount_rate: str = "0"
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        customer_id: str,
        plan_id: str,
        unit_price: Money,
        quantity: int = 1,
        period_days: int = 30,
        tax_rate: str = "0",
        discount_rate: str = "0",
        trial: bool = False,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[Subscription, SubscriptionCreated]":
        if not customer_id or not plan_id:
            raise BillingDomainError("customer_id and plan_id are required")
        if not isinstance(unit_price, Money) or not unit_price.is_positive:
            raise BillingDomainError("unit_price must be a positive Money")
        if quantity <= 0:
            raise BillingDomainError("quantity must be positive")
        if period_days <= 0:
            raise BillingDomainError("period_days must be positive")
        _validate_rate(tax_rate, "tax_rate")
        _validate_rate(discount_rate, "discount_rate", max_one=True)
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = SubscriptionCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            customer_id=customer_id,
            plan_id=plan_id,
            unit_price=unit_price.to_dict(),
            quantity=quantity,
            period_days=period_days,
            tax_rate=str(tax_rate),
            discount_rate=str(discount_rate),
            trial=trial,
        )
        sub = cls(aggregate_id=agg_id)
        sub.apply(evt)
        return sub, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Subscription":
        sub = cls(aggregate_id=aggregate_id)
        for e in events:
            sub.apply(e)
        return sub

    def activate(self, *, correlation_id: str) -> SubscriptionActivated:
        if self.state != SubscriptionState.TRIAL:
            raise BillingDomainError("only a TRIAL subscription can be activated")
        evt = SubscriptionActivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def change_quantity(
        self, *, quantity: int, correlation_id: str
    ) -> SubscriptionQuantityChanged:
        if self.state not in (SubscriptionState.TRIAL, SubscriptionState.ACTIVE):
            raise BillingDomainError("quantity can only change on TRIAL/ACTIVE")
        if quantity <= 0:
            raise BillingDomainError("quantity must be positive")
        evt = SubscriptionQuantityChanged(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            quantity=quantity,
        )
        self.apply(evt)
        return evt

    def suspend(self, *, reason: str, correlation_id: str) -> SubscriptionSuspended:
        if self.state != SubscriptionState.ACTIVE:
            raise BillingDomainError("only an ACTIVE subscription can be suspended")
        evt = SubscriptionSuspended(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def reactivate(self, *, correlation_id: str) -> SubscriptionReactivated:
        if self.state != SubscriptionState.PAST_DUE:
            raise BillingDomainError("only a PAST_DUE subscription can be reactivated")
        evt = SubscriptionReactivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def cancel(self, *, reason: str, correlation_id: str) -> SubscriptionCancelled:
        if self.state == SubscriptionState.CANCELLED:
            raise BillingDomainError("subscription is already cancelled")
        evt = SubscriptionCancelled(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def period_charge(self) -> Dict[str, Any]:
        """Read-only preview of the recurring net/discount/tax/total."""
        try:
            net = line_total(self.unit_price, self.quantity)  # type: ignore[arg-type]
            discounted = apply_discount(net, self.discount_rate)
            tax = tax_amount(discounted, self.tax_rate)
            total = discounted.add(tax)
        except BillingError as exc:
            raise BillingDomainError(str(exc)) from exc
        return {
            "net": net.to_dict(),
            "discounted": discounted.to_dict(),
            "tax": tax.to_dict(),
            "total": total.to_dict(),
        }

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise BillingDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_SubscriptionCreated(self, e: SubscriptionCreated) -> None:
        self.state = SubscriptionState.TRIAL if e.trial else SubscriptionState.ACTIVE
        self.customer_id = e.customer_id
        self.plan_id = e.plan_id
        self.unit_price = Money.from_dict(e.unit_price)
        self.quantity = e.quantity
        self.period_days = e.period_days
        self.tax_rate = e.tax_rate
        self.discount_rate = e.discount_rate

    def _apply_SubscriptionActivated(self, e: SubscriptionActivated) -> None:
        self.state = SubscriptionState.ACTIVE

    def _apply_SubscriptionQuantityChanged(
        self, e: SubscriptionQuantityChanged
    ) -> None:
        self.quantity = e.quantity

    def _apply_SubscriptionSuspended(self, e: SubscriptionSuspended) -> None:
        self.state = SubscriptionState.PAST_DUE

    def _apply_SubscriptionReactivated(self, e: SubscriptionReactivated) -> None:
        self.state = SubscriptionState.ACTIVE

    def _apply_SubscriptionCancelled(self, e: SubscriptionCancelled) -> None:
        self.state = SubscriptionState.CANCELLED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "subscriptionId": self.aggregate_id,
            "state": self.state.value,
            "customerId": self.customer_id,
            "planId": self.plan_id,
            "unitPrice": self.unit_price.to_dict() if self.unit_price else None,
            "quantity": self.quantity,
            "periodDays": self.period_days,
            "taxRate": self.tax_rate,
            "discountRate": self.discount_rate,
            "version": self.version,
        }


# --------------------------------------------------------------------------- Invoice


@dataclass
class Invoice:
    aggregate_id: str
    state: InvoiceState = InvoiceState.DRAFT
    customer_id: str = ""
    currency: str = ""
    tax_rate: str = "0"
    discount_rate: str = "0"
    lines: List[Dict[str, Any]] = field(default_factory=list)
    subtotal: Optional[Money] = None
    discount: Optional[Money] = None
    taxable: Optional[Money] = None
    tax: Optional[Money] = None
    total: Optional[Money] = None
    payment_reference: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        customer_id: str,
        currency: str,
        tax_rate: str = "0",
        discount_rate: str = "0",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[Invoice, InvoiceCreated]":
        if not customer_id:
            raise BillingDomainError("customer_id is required")
        try:
            Money.zero(currency)
        except Exception as exc:
            raise BillingDomainError(str(exc)) from exc
        _validate_rate(tax_rate, "tax_rate")
        _validate_rate(discount_rate, "discount_rate", max_one=True)
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = InvoiceCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            customer_id=customer_id,
            currency=currency.upper(),
            tax_rate=str(tax_rate),
            discount_rate=str(discount_rate),
        )
        inv = cls(aggregate_id=agg_id)
        inv.apply(evt)
        return inv, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Invoice":
        inv = cls(aggregate_id=aggregate_id)
        for e in events:
            inv.apply(e)
        return inv

    def add_line(
        self,
        *,
        description: str,
        unit_price: Money,
        quantity: str,
        correlation_id: str,
    ) -> LineAdded:
        if self.state != InvoiceState.DRAFT:
            raise BillingDomainError("lines can only be added to a DRAFT invoice")
        if not description:
            raise BillingDomainError("line description is required")
        if not isinstance(unit_price, Money) or unit_price.currency != self.currency:
            raise BillingDomainError("unit_price currency must match invoice currency")
        try:
            net = line_total(unit_price, quantity)
        except BillingError as exc:
            raise BillingDomainError(str(exc)) from exc
        evt = LineAdded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            description=description,
            unit_price=unit_price.to_dict(),
            quantity=str(quantity),
            net=net.to_dict(),
        )
        self.apply(evt)
        return evt

    def issue(self, *, correlation_id: str) -> InvoiceIssued:
        if self.state != InvoiceState.DRAFT:
            raise BillingDomainError("only a DRAFT invoice can be issued")
        if not self.lines:
            raise BillingDomainError("cannot issue an invoice with no lines")
        try:
            subtotal = sum_money(
                (Money.from_dict(ln["net"]) for ln in self.lines), self.currency
            )
            discounted = apply_discount(subtotal, self.discount_rate)
            discount = subtotal.subtract(discounted)
            tax = tax_amount(discounted, self.tax_rate)
            total = discounted.add(tax)
        except BillingError as exc:
            raise BillingDomainError(str(exc)) from exc
        evt = InvoiceIssued(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            subtotal=subtotal.to_dict(),
            discount=discount.to_dict(),
            taxable=discounted.to_dict(),
            tax=tax.to_dict(),
            total=total.to_dict(),
        )
        self.apply(evt)
        return evt

    def propose_charge(self, *, runbook_id: str, correlation_id: str) -> ChargeProposed:
        """Issued invoice -> PROPOSE the collection. Never charges here."""
        if self.state != InvoiceState.ISSUED:
            raise BillingDomainError(
                "charge can only be proposed for an ISSUED invoice"
            )
        evt = ChargeProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            total=self.total.to_dict(),  # type: ignore[union-attr]
        )
        self.apply(evt)
        return evt

    def mark_paid(self, *, payment_reference: str, correlation_id: str) -> InvoicePaid:
        if self.state != InvoiceState.CHARGE_PROPOSED:
            raise BillingDomainError(
                "only a charge-proposed invoice can be marked paid"
            )
        if not payment_reference:
            raise BillingDomainError("payment_reference is required")
        evt = InvoicePaid(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            payment_reference=payment_reference,
        )
        self.apply(evt)
        return evt

    def void(self, *, reason: str, correlation_id: str) -> InvoiceVoided:
        if self.state not in (InvoiceState.DRAFT, InvoiceState.ISSUED):
            raise BillingDomainError("only a DRAFT or ISSUED invoice can be voided")
        evt = InvoiceVoided(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise BillingDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_InvoiceCreated(self, e: InvoiceCreated) -> None:
        self.state = InvoiceState.DRAFT
        self.customer_id = e.customer_id
        self.currency = e.currency
        self.tax_rate = e.tax_rate
        self.discount_rate = e.discount_rate

    def _apply_LineAdded(self, e: LineAdded) -> None:
        self.lines.append(
            {
                "description": e.description,
                "unit_price": e.unit_price,
                "quantity": e.quantity,
                "net": e.net,
            }
        )

    def _apply_InvoiceIssued(self, e: InvoiceIssued) -> None:
        self.state = InvoiceState.ISSUED
        self.subtotal = Money.from_dict(e.subtotal)
        self.discount = Money.from_dict(e.discount)
        self.taxable = Money.from_dict(e.taxable)
        self.tax = Money.from_dict(e.tax)
        self.total = Money.from_dict(e.total)

    def _apply_ChargeProposed(self, e: ChargeProposed) -> None:
        self.state = InvoiceState.CHARGE_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_InvoicePaid(self, e: InvoicePaid) -> None:
        self.state = InvoiceState.PAID
        self.payment_reference = e.payment_reference

    def _apply_InvoiceVoided(self, e: InvoiceVoided) -> None:
        self.state = InvoiceState.VOID

    def snapshot(self) -> Dict[str, Any]:
        return {
            "invoiceId": self.aggregate_id,
            "state": self.state.value,
            "customerId": self.customer_id,
            "currency": self.currency,
            "taxRate": self.tax_rate,
            "discountRate": self.discount_rate,
            "lines": [
                {
                    "description": ln["description"],
                    "unitPrice": ln["unit_price"],
                    "quantity": ln["quantity"],
                    "net": ln["net"],
                }
                for ln in self.lines
            ],
            "subtotal": self.subtotal.to_dict() if self.subtotal else None,
            "discount": self.discount.to_dict() if self.discount else None,
            "taxable": self.taxable.to_dict() if self.taxable else None,
            "tax": self.tax.to_dict() if self.tax else None,
            "total": self.total.to_dict() if self.total else None,
            "paymentReference": self.payment_reference,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- CreditNote


@dataclass
class CreditNote:
    aggregate_id: str
    state: CreditNoteState = CreditNoteState.DRAFT
    invoice_id: str = ""
    currency: str = ""
    amount: Optional[Money] = None
    reason: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        invoice_id: str,
        amount: Money,
        reason: str = "",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[CreditNote, CreditNoteCreated]":
        if not invoice_id:
            raise BillingDomainError("invoice_id is required")
        if not isinstance(amount, Money) or not amount.is_positive:
            raise BillingDomainError("amount must be a positive Money")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = CreditNoteCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            invoice_id=invoice_id,
            currency=amount.currency,
            amount=amount.to_dict(),
            reason=reason,
        )
        cn = cls(aggregate_id=agg_id)
        cn.apply(evt)
        return cn, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "CreditNote":
        cn = cls(aggregate_id=aggregate_id)
        for e in events:
            cn.apply(e)
        return cn

    def issue(self, *, correlation_id: str) -> CreditNoteIssued:
        if self.state != CreditNoteState.DRAFT:
            raise BillingDomainError("only a DRAFT credit note can be issued")
        evt = CreditNoteIssued(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def propose_refund(self, *, runbook_id: str, correlation_id: str) -> RefundProposed:
        """Issued credit note -> PROPOSE a refund payout. Never pays out here."""
        if self.state != CreditNoteState.ISSUED:
            raise BillingDomainError("refund can only be proposed for an ISSUED note")
        evt = RefundProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            amount=self.amount.to_dict(),  # type: ignore[union-attr]
        )
        self.apply(evt)
        return evt

    def apply_note(self, *, correlation_id: str) -> CreditNoteApplied:
        if self.state != CreditNoteState.REFUND_PROPOSED:
            raise BillingDomainError("only a refund-proposed note can be applied")
        evt = CreditNoteApplied(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise BillingDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_CreditNoteCreated(self, e: CreditNoteCreated) -> None:
        self.state = CreditNoteState.DRAFT
        self.invoice_id = e.invoice_id
        self.currency = e.currency
        self.amount = Money.from_dict(e.amount)
        self.reason = e.reason

    def _apply_CreditNoteIssued(self, e: CreditNoteIssued) -> None:
        self.state = CreditNoteState.ISSUED

    def _apply_RefundProposed(self, e: RefundProposed) -> None:
        self.state = CreditNoteState.REFUND_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_CreditNoteApplied(self, e: CreditNoteApplied) -> None:
        self.state = CreditNoteState.APPLIED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "creditNoteId": self.aggregate_id,
            "state": self.state.value,
            "invoiceId": self.invoice_id,
            "currency": self.currency,
            "amount": self.amount.to_dict() if self.amount else None,
            "reason": self.reason,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- helpers


def _validate_rate(rate: str, what: str, *, max_one: bool = False) -> None:
    try:
        r = Decimal(str(rate))
    except Exception as exc:
        raise BillingDomainError(f"invalid {what}: {rate!r}") from exc
    if r < 0:
        raise BillingDomainError(f"{what} must be non-negative")
    if max_one and r > 1:
        raise BillingDomainError(f"{what} must be between 0 and 1")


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
