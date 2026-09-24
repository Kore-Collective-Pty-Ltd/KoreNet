"""KorePay — HTTP surface (FastAPI).

Exposes three bounded contexts, all propose-only for value-moving actions:

  Payments .. initiate / validate / approve / PROPOSE settlement (gated) / mark
      settled / return / cancel + audit. Debtor & creditor IBAN (ISO 13616
      mod-97) and BIC (ISO 9362) are validated on initiate; invalid parties are
      rejected 400.
  Batches ... open / add instruction / seal (freeze control total) / PROPOSE
      submission (gated) / mark submitted + audit.
  Mandates .. create (validated debtor IBAN) / suspend / reactivate / revoke /
      PROPOSE collection (gated) + audit.

DOCTRINE — nothing moves value. An approved payment reaches SETTLEMENT_PROPOSED,
a sealed batch reaches SUBMISSION_PROPOSED, a collection stops at CollectionProposed;
the actual money movement is a gated runbook-executor action (CONFIRM RUNBOOK
EXECUTION + PNR preflight). All money is exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

from domain import (  # noqa: E402
    Mandate,
    Party,
    PayError,
    PaymentBatch,
    PaymentInstruction,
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
SERVICE = "korepay"
SETTLE_RUNBOOK = "RB-PAY-SETTLE-001"
SUBMIT_RUNBOOK = "RB-PAY-BATCH-SUBMIT-001"
COLLECT_RUNBOOK = "RB-PAY-COLLECT-001"

app = FastAPI(title="KorePay", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_payments = Repository(_store, _publisher, PaymentInstruction.rehydrate)
_batches = Repository(_store, _publisher, PaymentBatch.rehydrate)
_mandates = Repository(_store, _publisher, Mandate.rehydrate)


def _cid(x: Optional[str]) -> str:
    return x or str(uuid.uuid4())


def _money(amount: str, currency: str) -> Money:
    try:
        return Money.of(amount, currency)
    except (MoneyError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=f"invalid money: {exc}")


def _party(spec: "PartyReq") -> Party:
    try:
        return Party.build(name=spec.name, iban=spec.iban, bic=spec.bic)
    except PayError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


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
        "runbooks": [SETTLE_RUNBOOK, SUBMIT_RUNBOOK, COLLECT_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class PartyReq(BaseModel):
    name: str
    iban: str
    bic: str = ""


class InitiatePaymentReq(BaseModel):
    debtor: PartyReq
    creditor: PartyReq
    amount: MoneyReq
    rail: str = "SEPA"
    end_to_end_id: str = ""
    remittance_info: str = ""


class ApproveReq(BaseModel):
    approver: str


class SettledReq(BaseModel):
    settlement_reference: str


class ReturnReq(BaseModel):
    reason_code: str
    reason: str = ""


class ReasonReq(BaseModel):
    reason: str = ""


class OpenBatchReq(BaseModel):
    name: str
    currency: str


class AddInstructionReq(BaseModel):
    instruction_id: str
    amount: MoneyReq


class SubmittedReq(BaseModel):
    submission_reference: str


class CreateMandateReq(BaseModel):
    mandate_reference: str
    debtor: PartyReq
    creditor_id: str
    scheme: str = "CORE"


class AmountReq(BaseModel):
    amount: MoneyReq


# ================================================================= payments


def _payment_or_404(pid: str) -> PaymentInstruction:
    p = _payments.load(pid)
    if p is None:
        raise HTTPException(status_code=404, detail="payment not found")
    return p


@app.post("/api/v1/payments")
def initiate_payment(
    req: InitiatePaymentReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    debtor = _party(req.debtor)
    creditor = _party(req.creditor)
    amount = _money(req.amount.amount, req.amount.currency)
    try:
        pi, evt = PaymentInstruction.initiate(
            debtor=debtor,
            creditor=creditor,
            amount=amount,
            rail=req.rail,
            end_to_end_id=req.end_to_end_id,
            remittance_info=req.remittance_info,
            correlation_id=cid,
        )
    except PayError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _payments.save_new(pi.aggregate_id, [evt])
    return pi.snapshot()


@app.post("/api/v1/payments/{payment_id}/validate")
def validate_payment(
    payment_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_payment(payment_id, "validate", _cid(x_correlation_id))


@app.post("/api/v1/payments/{payment_id}/approve")
def approve_payment(
    payment_id: str, req: ApproveReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_payment(
        payment_id, "approve", _cid(x_correlation_id), approver=req.approver
    )


@app.post("/api/v1/payments/{payment_id}/propose-settlement")
def propose_payment_settlement(
    payment_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_payment(
        payment_id,
        "propose_settlement",
        _cid(x_correlation_id),
        runbook_id=SETTLE_RUNBOOK,
    )
    snap["gatedExecution"] = _gate(
        SETTLE_RUNBOOK,
        "Payment settlement is not executed here — confirm the runbook to move funds.",
    )
    return snap


@app.post("/api/v1/payments/{payment_id}/settled")
def settle_payment(
    payment_id: str, req: SettledReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_payment(
        payment_id,
        "mark_settled",
        _cid(x_correlation_id),
        settlement_reference=req.settlement_reference,
    )


@app.post("/api/v1/payments/{payment_id}/return")
def return_payment(
    payment_id: str, req: ReturnReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_payment(
        payment_id,
        "return_payment",
        _cid(x_correlation_id),
        reason_code=req.reason_code,
        reason=req.reason,
    )


@app.post("/api/v1/payments/{payment_id}/cancel")
def cancel_payment(
    payment_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_payment(
        payment_id, "cancel", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/payments/{payment_id}")
def get_payment(payment_id: str) -> Dict[str, Any]:
    return _payment_or_404(payment_id).snapshot()


@app.get("/api/v1/payments/{payment_id}/audit")
def payment_audit(payment_id: str) -> Dict[str, Any]:
    _payment_or_404(payment_id)
    return {"instructionId": payment_id, "events": _payments.audit_trail(payment_id)}


def _mutate_payment(
    payment_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    pi = _payment_or_404(payment_id)
    version = pi.version
    try:
        evt = getattr(pi, command)(correlation_id=cid, **kwargs)
        _payments.append(payment_id, [evt], version)
    except (PayError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return pi.snapshot()


# ================================================================= batches


def _batch_or_404(bid: str) -> PaymentBatch:
    b = _batches.load(bid)
    if b is None:
        raise HTTPException(status_code=404, detail="batch not found")
    return b


@app.post("/api/v1/batches")
def open_batch(
    req: OpenBatchReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        b, evt = PaymentBatch.open(
            name=req.name, currency=req.currency, correlation_id=cid
        )
    except PayError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _batches.save_new(b.aggregate_id, [evt])
    return b.snapshot()


@app.post("/api/v1/batches/{batch_id}/instructions")
def add_instruction(
    batch_id: str,
    req: AddInstructionReq,
    x_correlation_id: Optional[str] = Header(None),
) -> Dict[str, Any]:
    amount = _money(req.amount.amount, req.amount.currency)
    return _mutate_batch(
        batch_id,
        "add_instruction",
        _cid(x_correlation_id),
        instruction_id=req.instruction_id,
        amount=amount,
    )


@app.post("/api/v1/batches/{batch_id}/seal")
def seal_batch(
    batch_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_batch(batch_id, "seal", _cid(x_correlation_id))


@app.post("/api/v1/batches/{batch_id}/propose-submission")
def propose_batch_submission(
    batch_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_batch(
        batch_id,
        "propose_submission",
        _cid(x_correlation_id),
        runbook_id=SUBMIT_RUNBOOK,
    )
    snap["gatedExecution"] = _gate(
        SUBMIT_RUNBOOK,
        "Batch submission is not executed here — confirm the runbook to submit to the rail.",
    )
    return snap


@app.post("/api/v1/batches/{batch_id}/submitted")
def mark_batch_submitted(
    batch_id: str, req: SubmittedReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_batch(
        batch_id,
        "mark_submitted",
        _cid(x_correlation_id),
        submission_reference=req.submission_reference,
    )


@app.get("/api/v1/batches/{batch_id}")
def get_batch(batch_id: str) -> Dict[str, Any]:
    return _batch_or_404(batch_id).snapshot()


@app.get("/api/v1/batches/{batch_id}/audit")
def batch_audit(batch_id: str) -> Dict[str, Any]:
    _batch_or_404(batch_id)
    return {"batchId": batch_id, "events": _batches.audit_trail(batch_id)}


def _mutate_batch(
    batch_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    b = _batch_or_404(batch_id)
    version = b.version
    try:
        evt = getattr(b, command)(correlation_id=cid, **kwargs)
        _batches.append(batch_id, [evt], version)
    except (PayError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return b.snapshot()


# ================================================================= mandates


def _mandate_or_404(mid: str) -> Mandate:
    m = _mandates.load(mid)
    if m is None:
        raise HTTPException(status_code=404, detail="mandate not found")
    return m


@app.post("/api/v1/mandates")
def create_mandate(
    req: CreateMandateReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    debtor = _party(req.debtor)
    try:
        m, evt = Mandate.create(
            mandate_reference=req.mandate_reference,
            debtor=debtor,
            creditor_id=req.creditor_id,
            scheme=req.scheme,
            correlation_id=cid,
        )
    except PayError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _mandates.save_new(m.aggregate_id, [evt])
    return m.snapshot()


@app.post("/api/v1/mandates/{mandate_id}/suspend")
def suspend_mandate(
    mandate_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_mandate(
        mandate_id, "suspend", _cid(x_correlation_id), reason=req.reason
    )


@app.post("/api/v1/mandates/{mandate_id}/reactivate")
def reactivate_mandate(
    mandate_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_mandate(mandate_id, "reactivate", _cid(x_correlation_id))


@app.post("/api/v1/mandates/{mandate_id}/revoke")
def revoke_mandate(
    mandate_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_mandate(
        mandate_id, "revoke", _cid(x_correlation_id), reason=req.reason
    )


@app.post("/api/v1/mandates/{mandate_id}/propose-collection")
def propose_collection(
    mandate_id: str, req: AmountReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    amount = _money(req.amount.amount, req.amount.currency)
    m = _mandate_or_404(mandate_id)
    version = m.version
    try:
        evt = m.propose_collection(
            amount, runbook_id=COLLECT_RUNBOOK, correlation_id=cid
        )
        _mandates.append(mandate_id, [evt], version)
    except (PayError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    snap = m.snapshot()
    snap["gatedExecution"] = _gate(
        COLLECT_RUNBOOK,
        "Direct-debit collection is not executed here — confirm the runbook to pull funds.",
    )
    return snap


@app.get("/api/v1/mandates/{mandate_id}")
def get_mandate(mandate_id: str) -> Dict[str, Any]:
    return _mandate_or_404(mandate_id).snapshot()


@app.get("/api/v1/mandates/{mandate_id}/audit")
def mandate_audit(mandate_id: str) -> Dict[str, Any]:
    _mandate_or_404(mandate_id)
    return {"mandateId": mandate_id, "events": _mandates.audit_trail(mandate_id)}


def _mutate_mandate(
    mandate_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    m = _mandate_or_404(mandate_id)
    version = m.version
    try:
        evt = getattr(m, command)(correlation_id=cid, **kwargs)
        _mandates.append(mandate_id, [evt], version)
    except (PayError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return m.snapshot()
