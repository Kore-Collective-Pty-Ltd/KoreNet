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

import hashlib
import json
import os
import sys
import threading
import uuid
from typing import Any, Dict, Mapping, Optional

sys.path.insert(0, os.path.dirname(__file__))

from domain import (  # noqa: E402
    Mandate,
    Party,
    PayError,
    PaymentBatch,
    PaymentInstruction,
    pt_instruction_hash,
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


# ------------------------------------------- durable outcome-decision log ---
# Settlement truth (BYPASS remediation): ``mark_settled`` must resolve a
# decision that was RECORDED server-side — a decision object minted inline in
# the request body is never trusted. Decisions are appended to an
# ``OutcomeDecisionLog`` (KoreID-chained) via ``POST /api/v1/outcome-decisions``
# and persisted to a JSONL file (``KOREPAY_DECISION_LOG_PATH``) so they survive
# restarts wherever the store volume does. ``settle_payment`` looks the
# ``decision_id`` up in this durable index and rejects anything that does not
# resolve — caller-minted decisions fail closed.
try:
    import payment_truth as _pt  # noqa: E402
except ImportError:  # pragma: no cover - dev checkout layout fallback
    _pt_dir = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "shared")
    )
    if _pt_dir not in sys.path:
        sys.path.insert(0, _pt_dir)
    try:
        import payment_truth as _pt  # type: ignore[no-redef]  # noqa: E402
    except ImportError:
        _pt = None

_DECISION_LOG_PATH = os.environ.get("KOREPAY_DECISION_LOG_PATH", "").strip()
_AUTHORISED_DECIDERS = {
    d.strip()
    for d in os.environ.get("KOREPAY_AUTHORISED_DECIDERS", "").split(",")
    if d.strip()
}
_decisions_lock = threading.Lock()
_outcome_decisions = _pt.OutcomeDecisionLog() if _pt is not None else None
_decision_index: Dict[str, Dict[str, Any]] = {}
_decisions_loaded = False


def _load_decision_index() -> None:
    """Hydrate the durable decision index from the JSONL log (once)."""
    global _decisions_loaded
    with _decisions_lock:
        if _decisions_loaded:
            return
        _decisions_loaded = True
        if not _DECISION_LOG_PATH or not os.path.isfile(_DECISION_LOG_PATH):
            return
        try:
            with open(_DECISION_LOG_PATH, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except ValueError:
                        continue
                    did = str(rec.get("decision_id") or "").strip()
                    if did:
                        _decision_index[did] = rec
        except OSError as exc:
            emit_error(
                "infrastructure",
                "DECISION_LOG_LOAD_FAILED",
                str(exc),
                correlation_id="startup",
                severity="CRITICAL",
            )
            _decision_index.clear()  # fail closed: nothing resolves


def _record_outcome_decision(
    *,
    decision: str,
    scope: str,
    rule_id: str,
    decider: str,
    next_authorised_action: str,
    rule_version: str = "1",
    evidence_ref: str = "",
) -> Dict[str, Any]:
    """Record a KoreID-chained InternalOutcomeDecision and persist it."""
    if _outcome_decisions is None or _pt is None:
        raise HTTPException(
            status_code=503, detail="payment-truth controls unavailable"
        )
    if _AUTHORISED_DECIDERS and decider not in _AUTHORISED_DECIDERS:
        raise HTTPException(
            status_code=403,
            detail="decider is not an authorised outcome decider",
        )
    with _decisions_lock:
        try:
            rec = _outcome_decisions.record(
                decision=decision,
                scope=scope,
                rule_id=rule_id,
                rule_version=rule_version,
                decider=decider,
                next_authorised_action=next_authorised_action,
                evidence_ref=evidence_ref,
            )
        except _pt.PaymentTruthError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        body = rec.as_dict()
        _decision_index[rec.decision_id] = body
        if _DECISION_LOG_PATH:
            try:
                parent = os.path.dirname(_DECISION_LOG_PATH)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with open(_DECISION_LOG_PATH, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(body, sort_keys=True) + "\n")
            except OSError as exc:
                emit_error(
                    "infrastructure",
                    "DECISION_LOG_APPEND_FAILED",
                    str(exc),
                    correlation_id=rec.decision_id,
                    severity="CRITICAL",
                )
                raise HTTPException(
                    status_code=503, detail="decision log is not durable"
                )
        return body


def _resolve_recorded_decision(decision: Any, *, context: str) -> Dict[str, Any]:
    """Return the durable decision record referenced by ``decision_id``.

    Caller-minted decision fields are never trusted: only the recorded record
    is returned. Any decision fields the caller echoed alongside the id must
    match the record exactly — a mismatch is a tamper attempt (fail closed).
    """
    _load_decision_index()
    if not isinstance(decision, Mapping):
        raise HTTPException(
            status_code=409,
            detail=(
                f"{context}: decision must be an object carrying the "
                "decision_id of a server-recorded outcome decision"
            ),
        )
    did = str(
        decision.get("decision_id") or decision.get("decisionId") or ""
    ).strip()
    if not did:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{context}: decision_id of a recorded outcome decision is "
                "required — inline/caller-minted decisions are rejected "
                "(fail-closed)"
            ),
        )
    rec = _decision_index.get(did)
    if rec is None:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{context}: decision_id {did!r} does not resolve to a "
                "recorded outcome decision"
            ),
        )
    aliases = {
        "decision": ("decision", "verdict"),
        "scope": ("scope",),
        "rule_id": ("rule_id", "rule"),
        "rule_version": ("rule_version", "ruleVersion"),
        "evidence_ref": ("evidence_ref", "evidence"),
        "decider": ("decider",),
        "next_authorised_action": ("next_authorised_action", "nextAction"),
    }
    for canonical, names in aliases.items():
        supplied = ""
        for name in names:
            value = str(decision.get(name) or "").strip()
            if value:
                supplied = value
                break
        recorded = str(rec.get(canonical) or "").strip()
        if supplied and recorded and supplied != recorded:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"{context}: decision field {canonical!r} does not match "
                    "the recorded decision — refusing caller-amended "
                    "authority (fail-closed)"
                ),
            )
    if str(rec.get("decision")) == "fail_closed":
        raise HTTPException(
            status_code=409,
            detail=(
                f"{context}: recorded decision {did} is fail_closed — "
                "refusing to mark this outcome; reconciliation continues"
            ),
        )
    return rec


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
    # Must carry ``decision_id`` of a server-recorded outcome decision —
    # caller-minted decision objects are rejected (fail-closed).
    decision: Dict[str, Any]


class OutcomeDecisionReq(BaseModel):
    """Request body for POST /api/v1/outcome-decisions."""

    decision: str
    scope: str
    rule_id: str = ""
    rule_version: str = "1"
    decider: str
    next_authorised_action: str
    evidence_ref: str = ""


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
    decision: Dict[str, Any]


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


# --- payment idempotency (payment id + instruction hash) -------------------
# Retries, delayed callbacks, failover and node recovery must not mint a
# second payment. The dedup index maps end_to_end_id / instruction hash to the
# original aggregate; it is rebuilt lazily from the event streams so it
# survives process restart wherever the store does.
_idem_lock = threading.Lock()
_idem_index: Optional[Dict[str, str]] = None


def _dedup_index() -> Dict[str, str]:
    global _idem_index
    with _idem_lock:
        if _idem_index is None:
            index: Dict[str, str] = {}
            for aid in _store.all_ids():
                for evt in _store.load(aid):
                    if type(evt).__name__ == "PaymentInitiated":
                        if evt.end_to_end_id:
                            index.setdefault(evt.end_to_end_id, aid)
                        if evt.instruction_hash:
                            index.setdefault(evt.instruction_hash, aid)
            _idem_index = index
    return _idem_index


def _dedup_remember(key: str, ihash: str, aggregate_id: str) -> None:
    index = _dedup_index()
    index[key] = aggregate_id
    index[ihash] = aggregate_id


@app.post("/api/v1/payments")
def initiate_payment(
    req: InitiatePaymentReq,
    x_correlation_id: Optional[str] = Header(None),
    x_idempotency_key: Optional[str] = Header(None),
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    debtor = _party(req.debtor)
    creditor = _party(req.creditor)
    amount = _money(req.amount.amount, req.amount.currency)

    dedup_key = (
        req.end_to_end_id
        or x_idempotency_key
        or pt_instruction_hash(
            {
                "debtor": debtor.to_dict(),
                "creditor": creditor.to_dict(),
                "amount": amount.to_dict(),
                "rail": req.rail,
                "endToEndId": "",
                "remittanceInfo": req.remittance_info,
            }
        )
    )
    # Aggregate id is pinned to the dedup key BEFORE the instruction hash, so
    # the domain's `end_to_end_id or agg_id` convention hashes identically on
    # every retry.
    pinned_id = "idem-" + hashlib.sha256(dedup_key.encode("utf-8")).hexdigest()[:32]
    ihash = pt_instruction_hash(
        {
            "debtor": debtor.to_dict(),
            "creditor": creditor.to_dict(),
            "amount": amount.to_dict(),
            "rail": req.rail,
            "endToEndId": req.end_to_end_id or pinned_id,
            "remittanceInfo": req.remittance_info,
        }
    )

    def _replay(existing_id: str) -> Dict[str, Any]:
        prior = _payments.load(existing_id)
        if prior is None:
            raise HTTPException(status_code=409, detail="idempotency index stale")
        snap = prior.snapshot()
        if prior.instruction_hash and prior.instruction_hash != ihash:
            # Same dedup key, different instruction — never silently
            # resubmit: the original remains the only payment.
            raise HTTPException(
                status_code=409,
                detail=(
                    "idempotency conflict: this key was already used with a "
                    "different instruction payload; the original payment "
                    f"({existing_id}) is preserved"
                ),
            )
        snap["duplicate"] = True
        snap["replayed"] = True
        return snap

    existing_id = _dedup_index().get(dedup_key) or _dedup_index().get(ihash)
    if existing_id is not None:
        return _replay(existing_id)

    # Write-boundary fence: the aggregate id is pinned to the dedup key, so
    # two replicas racing the in-memory index still converge on ONE stream —
    # the loser hits the SQL unique constraint (expected_version=0 conflict)
    # and replays the winner's payment instead of minting a duplicate.
    try:
        pi, evt = PaymentInstruction.initiate(
            debtor=debtor,
            creditor=creditor,
            amount=amount,
            rail=req.rail,
            end_to_end_id=req.end_to_end_id,
            remittance_info=req.remittance_info,
            correlation_id=cid,
            aggregate_id=pinned_id,
        )
    except PayError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    try:
        _payments.save_new(pi.aggregate_id, [evt])
    except ConcurrencyError:
        return _replay(pi.aggregate_id)
    _dedup_remember(dedup_key, ihash, pi.aggregate_id)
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


@app.post("/api/v1/outcome-decisions")
def record_outcome_decision(
    req: OutcomeDecisionReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    """Record a durable InternalOutcomeDecision (KoreID-chained).

    This is the ONLY way a decision becomes visible to ``mark_settled`` —
    decisions are never minted inline on the settlement call itself.
    """
    return _record_outcome_decision(
        decision=req.decision,
        scope=req.scope,
        rule_id=req.rule_id,
        rule_version=req.rule_version,
        decider=req.decider,
        next_authorised_action=req.next_authorised_action,
        evidence_ref=req.evidence_ref,
    )


@app.post("/api/v1/payments/{payment_id}/settled")
def settle_payment(
    payment_id: str, req: SettledReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    recorded = _resolve_recorded_decision(
        req.decision, context="payment.mark_settled"
    )
    return _mutate_payment(
        payment_id,
        "mark_settled",
        _cid(x_correlation_id),
        settlement_reference=req.settlement_reference,
        decision=recorded,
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
    recorded = _resolve_recorded_decision(
        req.decision, context="batch.mark_submitted"
    )
    return _mutate_batch(
        batch_id,
        "mark_submitted",
        _cid(x_correlation_id),
        submission_reference=req.submission_reference,
        decision=recorded,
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
