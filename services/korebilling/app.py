"""KoreBilling — HTTP surface (FastAPI).

Exposes three bounded contexts. Billing math (line totals, discount, tax,
proration) is exact-decimal; the only value-moving actions are propose-only and
gated:

  Subscriptions . create / activate / change quantity / suspend / reactivate /
      cancel / period charge preview (read-only) / get + audit.
  Invoices ...... create / add line / issue (freeze totals) / PROPOSE charge
      (gated) / mark paid / void / get + audit.
  Credit notes .. create / issue / PROPOSE refund (gated) / apply / get + audit.

DOCTRINE — nothing moves value. An issued invoice reaches CHARGE_PROPOSED and a
credit note reaches REFUND_PROPOSED; the actual collection / payout is a gated
runbook-executor action (CONFIRM RUNBOOK EXECUTION + PNR preflight). All money is
exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# propose/mark-paid transitions are internal outcomes that advance workflow —
# each is now preceded by a durable InternalOutcomeDecision. These services
# NEVER hold settlement evidence: every payment-adjacent response carries
# canonicalEvidenceClass=None (an internal state claim is not rail settlement,
# destination posting, or beneficiary credit).
_shared_dir = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "shared")
)
if _shared_dir not in sys.path:
    sys.path.insert(0, _shared_dir)
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - shared not shipped in image
    _tw = None

from domain import (  # noqa: E402
    BillingDomainError,
    CreditNote,
    Invoice,
    Subscription,
)
from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from money import Money, MoneyError  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from store import (  # noqa: E402
    ConcurrencyError,
    EventPublisher,
    EventStore,
    Repository,
    emit_error,
)

VERSION = "1.0.0"
SERVICE = "korebilling"
CHARGE_RUNBOOK = "RB-BILLING-CHARGE-001"
REFUND_RUNBOOK = "RB-BILLING-REFUND-001"

app = FastAPI(title="KoreBilling", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_subs = Repository(_store, _publisher, Subscription.rehydrate)
_invoices = Repository(_store, _publisher, Invoice.rehydrate)
_credits = Repository(_store, _publisher, CreditNote.rehydrate)

# Durable internal-outcome decisions (KOREBILLING_DECISION_LOG_PATH; in-memory
# only when unset/unavailable). Internal opinions — never settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KOREBILLING_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:korebilling",
    )
    if _tw is not None
    else None
)


def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str,
    next_action: str,
) -> None:
    """Audit-only decision record; never blocks the domain transition."""
    if _DECISIONS is None:
        return
    try:
        _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break the API
        pass


def _cid(x: Optional[str]) -> str:
    return x or str(uuid.uuid4())


def _money(amount: str, currency: str) -> Money:
    try:
        return Money.of(amount, currency)
    except (MoneyError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=f"invalid money: {exc}")


def _gate(runbook_id: str, note: str) -> Dict[str, Any]:
    return {
        "runbookId": runbook_id,
        "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
        "note": note,
    }


@app.middleware("http")
async def correlation_mw(request: Request, call_next):
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    try:
        response = await call_next(request)
    except HTTPException:
        raise
    except Exception as exc:  # pragma: no cover - defensive
        emit_error(
            "infrastructure",
            "UNHANDLED",
            str(exc),
            correlation_id=cid,
            severity="CRITICAL",
        )
        return JSONResponse(
            status_code=500, content={"error": "internal", "correlationId": cid}
        )
    response.headers["X-Correlation-Id"] = cid
    return response


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {
        "status": "ready",
        "service": SERVICE,
        "executionMode": "propose-only",
        "runbooks": [CHARGE_RUNBOOK, REFUND_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class CreateSubscriptionReq(BaseModel):
    customer_id: str
    plan_id: str
    unit_price: MoneyReq
    quantity: int = 1
    period_days: int = 30
    tax_rate: str = "0"
    discount_rate: str = "0"
    trial: bool = False


class QuantityReq(BaseModel):
    quantity: int


class ReasonReq(BaseModel):
    reason: str = ""


class CreateInvoiceReq(BaseModel):
    customer_id: str
    currency: str
    tax_rate: str = "0"
    discount_rate: str = "0"


class AddLineReq(BaseModel):
    description: str
    unit_price: MoneyReq
    quantity: str


class PaidReq(BaseModel):
    payment_reference: str


class CreateCreditNoteReq(BaseModel):
    invoice_id: str
    amount: MoneyReq
    reason: str = ""


# ================================================================= subscriptions


def _sub_or_404(sid: str) -> Subscription:
    s = _subs.load(sid)
    if s is None:
        raise HTTPException(status_code=404, detail="subscription not found")
    return s


@app.post("/api/v1/subscriptions")
def create_subscription(
    req: CreateSubscriptionReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    unit_price = _money(req.unit_price.amount, req.unit_price.currency)
    try:
        sub, evt = Subscription.create(
            customer_id=req.customer_id,
            plan_id=req.plan_id,
            unit_price=unit_price,
            quantity=req.quantity,
            period_days=req.period_days,
            tax_rate=req.tax_rate,
            discount_rate=req.discount_rate,
            trial=req.trial,
            correlation_id=cid,
        )
    except BillingDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _subs.save_new(sub.aggregate_id, [evt])
    return sub.snapshot()


@app.post("/api/v1/subscriptions/{subscription_id}/activate")
def activate_subscription(
    subscription_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_sub(subscription_id, "activate", _cid(x_correlation_id))


@app.post("/api/v1/subscriptions/{subscription_id}/quantity")
def change_quantity(
    subscription_id: str,
    req: QuantityReq,
    x_correlation_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    return _mutate_sub(
        subscription_id,
        "change_quantity",
        _cid(x_correlation_id),
        quantity=req.quantity,
    )


@app.post("/api/v1/subscriptions/{subscription_id}/suspend")
def suspend_subscription(
    subscription_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_sub(
        subscription_id, "suspend", _cid(x_correlation_id), reason=req.reason
    )


@app.post("/api/v1/subscriptions/{subscription_id}/reactivate")
def reactivate_subscription(
    subscription_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_sub(subscription_id, "reactivate", _cid(x_correlation_id))


@app.post("/api/v1/subscriptions/{subscription_id}/cancel")
def cancel_subscription(
    subscription_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_sub(
        subscription_id, "cancel", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/subscriptions/{subscription_id}/charge-preview")
def charge_preview(subscription_id: str) -> Dict[str, Any]:
    sub = _sub_or_404(subscription_id)
    try:
        preview = sub.period_charge()
    except BillingDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"subscriptionId": subscription_id, **preview}


@app.get("/api/v1/subscriptions/{subscription_id}")
def get_subscription(subscription_id: str) -> Dict[str, Any]:
    return _sub_or_404(subscription_id).snapshot()


@app.get("/api/v1/subscriptions/{subscription_id}/audit")
def subscription_audit(subscription_id: str) -> Dict[str, Any]:
    _sub_or_404(subscription_id)
    return {
        "subscriptionId": subscription_id,
        "events": _subs.audit_trail(subscription_id),
    }


def _mutate_sub(
    subscription_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    sub = _sub_or_404(subscription_id)
    version = sub.version
    try:
        evt = getattr(sub, command)(correlation_id=cid, **kwargs)
        _subs.append(subscription_id, [evt], version)
    except (BillingDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return sub.snapshot()


# ================================================================= invoices


def _invoice_or_404(iid: str) -> Invoice:
    i = _invoices.load(iid)
    if i is None:
        raise HTTPException(status_code=404, detail="invoice not found")
    return i


@app.post("/api/v1/invoices")
def create_invoice(
    req: CreateInvoiceReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        inv, evt = Invoice.create(
            customer_id=req.customer_id,
            currency=req.currency,
            tax_rate=req.tax_rate,
            discount_rate=req.discount_rate,
            correlation_id=cid,
        )
    except BillingDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _invoices.save_new(inv.aggregate_id, [evt])
    return inv.snapshot()


@app.post("/api/v1/invoices/{invoice_id}/lines")
def add_line(
    invoice_id: str, req: AddLineReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    unit_price = _money(req.unit_price.amount, req.unit_price.currency)
    return _mutate_invoice(
        invoice_id,
        "add_line",
        _cid(x_correlation_id),
        description=req.description,
        unit_price=unit_price,
        quantity=req.quantity,
    )


@app.post("/api/v1/invoices/{invoice_id}/issue")
def issue_invoice(
    invoice_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_invoice(invoice_id, "issue", _cid(x_correlation_id))


@app.post("/api/v1/invoices/{invoice_id}/propose-charge")
def propose_charge(
    invoice_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_invoice(
        invoice_id, "propose_charge", _cid(x_correlation_id), runbook_id=CHARGE_RUNBOOK
    )
    _record_decision(
        scope=f"korebilling:invoice:{invoice_id}",
        decision="accept_for_purpose",
        rule_id="billing.propose-charge",
        evidence_ref=CHARGE_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before charging",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        CHARGE_RUNBOOK,
        "Invoice collection is not executed here — confirm the runbook to charge.",
    )
    return snap


@app.post("/api/v1/invoices/{invoice_id}/paid")
def mark_paid(
    invoice_id: str, req: PaidReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_invoice(
        invoice_id,
        "mark_paid",
        _cid(x_correlation_id),
        payment_reference=req.payment_reference,
    )
    # Caller-supplied payment_reference is an internal state claim only —
    # this service never sees settlement evidence, so the honest label is
    # null. The durable decision records what was accepted for internal
    # bookkeeping (accept_for_purpose citing the reference), not a
    # beneficiary-credit verdict.
    _record_decision(
        scope=f"korebilling:invoice:{invoice_id}",
        decision="accept_for_purpose",
        rule_id="billing.mark-paid",
        evidence_ref=req.payment_reference or "unspecified",
        next_action="reconcile against settlement evidence via korerecon",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "paid status is an internal claim against caller-supplied reference — "
        "not verified settlement or beneficiary credit evidence"
    )
    return snap


@app.post("/api/v1/invoices/{invoice_id}/void")
def void_invoice(
    invoice_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_invoice(
        invoice_id, "void", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/invoices/{invoice_id}")
def get_invoice(invoice_id: str) -> Dict[str, Any]:
    return _invoice_or_404(invoice_id).snapshot()


@app.get("/api/v1/invoices/{invoice_id}/audit")
def invoice_audit(invoice_id: str) -> Dict[str, Any]:
    _invoice_or_404(invoice_id)
    return {"invoiceId": invoice_id, "events": _invoices.audit_trail(invoice_id)}


def _mutate_invoice(
    invoice_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    inv = _invoice_or_404(invoice_id)
    version = inv.version
    try:
        evt = getattr(inv, command)(correlation_id=cid, **kwargs)
        _invoices.append(invoice_id, [evt], version)
    except (BillingDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return inv.snapshot()


# ================================================================= credit notes


def _credit_or_404(cnid: str) -> CreditNote:
    c = _credits.load(cnid)
    if c is None:
        raise HTTPException(status_code=404, detail="credit note not found")
    return c


@app.post("/api/v1/credit-notes")
def create_credit_note(
    req: CreateCreditNoteReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    amount = _money(req.amount.amount, req.amount.currency)
    try:
        cn, evt = CreditNote.create(
            invoice_id=req.invoice_id,
            amount=amount,
            reason=req.reason,
            correlation_id=cid,
        )
    except BillingDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _credits.save_new(cn.aggregate_id, [evt])
    return cn.snapshot()


@app.post("/api/v1/credit-notes/{credit_note_id}/issue")
def issue_credit_note(
    credit_note_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_credit(credit_note_id, "issue", _cid(x_correlation_id))


@app.post("/api/v1/credit-notes/{credit_note_id}/propose-refund")
def propose_refund(
    credit_note_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_credit(
        credit_note_id,
        "propose_refund",
        _cid(x_correlation_id),
        runbook_id=REFUND_RUNBOOK,
    )
    _record_decision(
        scope=f"korebilling:credit-note:{credit_note_id}",
        decision="accept_for_purpose",
        rule_id="billing.propose-refund",
        evidence_ref=REFUND_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before payout",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        REFUND_RUNBOOK,
        "Refund payout is not executed here — confirm the runbook to pay out.",
    )
    return snap


@app.post("/api/v1/credit-notes/{credit_note_id}/apply")
def apply_credit_note(
    credit_note_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_credit(credit_note_id, "apply_note", _cid(x_correlation_id))


@app.get("/api/v1/credit-notes/{credit_note_id}")
def get_credit_note(credit_note_id: str) -> Dict[str, Any]:
    return _credit_or_404(credit_note_id).snapshot()


@app.get("/api/v1/credit-notes/{credit_note_id}/audit")
def credit_note_audit(credit_note_id: str) -> Dict[str, Any]:
    _credit_or_404(credit_note_id)
    return {
        "creditNoteId": credit_note_id,
        "events": _credits.audit_trail(credit_note_id),
    }


def _mutate_credit(
    credit_note_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    cn = _credit_or_404(credit_note_id)
    version = cn.version
    try:
        evt = getattr(cn, command)(correlation_id=cid, **kwargs)
        _credits.append(credit_note_id, [evt], version)
    except (BillingDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return cn.snapshot()
