"""KoreBank core banking + ISO 20022 payments hub — HTTP surface (FastAPI).

The banking.korenet.cloud spine. Exposes:

  Ledger ......... open account, post balanced double-entry journal, balances, freeze
  Payments ....... draft -> validate -> PROPOSE (build pacs.008) — propose-only
  ISO 20022 ...... validate IBAN/BIC, generate UETR, build pacs.008 / pacs.002

DOCTRINE — this service NEVER executes or settles a payment. A payment order can
only reach PROPOSED: it emits the pacs.008 message (untransmitted) plus the id of
the gated runbook that WOULD execute it. Execution requires the runbook-executor
confirmation phrase + PNR preflight elsewhere. Money is Decimal everywhere.
"""

from __future__ import annotations

import logging
import os
import sys
import uuid
from typing import Any, Dict, List, Mapping, Optional

sys.path.insert(0, os.path.dirname(__file__))
_SHARED = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "shared"))
if os.path.isdir(_SHARED):
    sys.path.insert(0, _SHARED)

from fastapi import Body, FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse, PlainTextResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

import iso20022  # noqa: E402
from domain import (  # noqa: E402
    JournalLeg, Ledger, LedgerError, PaymentOrder,
)
from money import Money, MoneyError  # noqa: E402
from store import EventPublisher, EventStore, Repository, emit_error  # noqa: E402

# Canonical payment-truth contract (services/shared/payment_truth.py, copied
# flat into the service image); guarded import keeps degraded layouts working.
try:
    import payment_truth as _pt  # noqa: E402
except ImportError:  # pragma: no cover
    _pt = None

VERSION = "1.0.0"
SERVICE = "korebank-ledger"
RUNBOOK_ID = "RB-PAYMENT-EXECUTE-001"

app = FastAPI(title="KoreBank Core Ledger & ISO20022 Payments Hub", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_ledgers = Repository(_store, _publisher, Ledger.rehydrate)
_payments = Repository(_store, _publisher, PaymentOrder.rehydrate)

_log = logging.getLogger(SERVICE)


def _resolve_dedupe_path(env_prefix: str) -> Optional[str]:
    """Durable-by-default dedupe path resolution.

    Dedupe is durable by default: ``JsonlDedupeStore`` backs it at
    ``<DATA_DIR>/dedupe.jsonl`` so a restart/failover cannot re-mint a
    duplicate payment order. Override the file with ``<PREFIX>_DEDUPE_PATH``;
    override the directory with ``<PREFIX>_DATA_DIR`` (default
    ``/var/lib/korenet/<service>`` — mount persistent storage there or point
    ``_DEDUPE_PATH`` at shared storage for cross-replica safety).

    Explicit opt-out: set ``<PREFIX>_DEDUPE=off`` (also accepts
    false/0/no/disabled) to fall back to the in-memory store — a loud warning
    is emitted because restart duplicates become possible again.
    """
    flag = os.getenv(f"{env_prefix}_DEDUPE", "").strip().lower()
    if flag in ("0", "false", "no", "off", "disabled"):
        _log.warning(
            "%s_DEDUPE=%s — durable dedupe DISABLED; dedupe state is "
            "in-memory only and restart/failover duplicates are possible",
            env_prefix,
            flag,
        )
        return None
    explicit = os.getenv(f"{env_prefix}_DEDUPE_PATH")
    if explicit:
        return explicit
    data_dir = os.getenv(
        f"{env_prefix}_DATA_DIR", f"/var/lib/korenet/{SERVICE}"
    )
    return os.path.join(data_dir, "dedupe.jsonl")


_dedupe_path = _resolve_dedupe_path("KORELEDGER")
_dedupe = (
    _pt.PaymentDedupe(store=_pt.JsonlDedupeStore(_dedupe_path))
    if _pt is not None and _dedupe_path
    else (_pt.PaymentDedupe() if _pt is not None else None)
)
if _dedupe is not None and _dedupe_path:
    _log.info("durable dedupe enabled: %s", _dedupe_path)
_draft_index: Dict[str, str] = {}


def _instruction_digest(payload: Mapping[str, Any]) -> str:
    if _pt is not None:
        return _pt.instruction_digest(payload)
    import hashlib
    import json

    return hashlib.sha256(
        json.dumps(dict(payload), sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


def _cid(x: Optional[str]) -> str:
    return x or str(uuid.uuid4())


@app.middleware("http")
async def correlation_mw(request: Request, call_next):
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    request.state.correlation_id = cid
    try:
        response = await call_next(request)
    except Exception as exc:
        emit_error("infrastructure", "UNHANDLED", str(exc), correlation_id=cid,
                   severity="CRITICAL")
        return JSONResponse(status_code=500, content={"error": "internal", "correlationId": cid})
    response.headers["X-Correlation-Id"] = cid
    return response


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    try:
        _store.assert_ready()
    except Exception:
        emit_error("infrastructure", "PG_READINESS_FAILED", "Event store readiness failed", correlation_id="readiness")
        raise HTTPException(status_code=503, detail="event store unavailable")
    return {"status": "ready", "service": SERVICE, "executionMode": "propose-only",
            "settlementRunbook": RUNBOOK_ID}


# ------------------------------------------------------------------- models

class OpenAccountReq(BaseModel):
    ledger_id: str
    account_id: str
    account_type: str = "asset"
    currency: str = "USD"
    holder_kore_id: str = ""
    overdraft_limit: str = "0"


class LegReq(BaseModel):
    account_id: str
    direction: str
    amount: str


class JournalReq(BaseModel):
    ledger_id: str
    journal_id: str = ""
    currency: str
    narrative: str = ""
    legs: List[LegReq]


class PaymentDraftReq(BaseModel):
    amount: str = Field(..., description="decimal string")
    currency: str
    debtor_iban: str
    debtor_agent_bic: str
    creditor_name: str
    creditor_iban: str
    creditor_agent_bic: str
    remittance_info: str = ""
    idempotency_key: str = ""


# ------------------------------------------------------------------- ledger

@app.post("/api/v1/ledgers/accounts")
def open_account(req: OpenAccountReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    led = _ledgers.load(req.ledger_id) or Ledger.create(aggregate_id=req.ledger_id)
    v = led.version
    try:
        evt = led.open_account(account_id=req.account_id, account_type=req.account_type,
                               currency=req.currency, holder_kore_id=req.holder_kore_id,
                               overdraft_limit=req.overdraft_limit, correlation_id=cid)
    except LedgerError as e:
        raise HTTPException(status_code=400, detail=str(e))
    if v == 0:
        _ledgers.save_new(led.aggregate_id, [evt])
    else:
        _ledgers.append(led.aggregate_id, [evt], v)
    return {"correlationId": cid, "ledger": led.snapshot()}


@app.post("/api/v1/ledgers/journals")
def post_journal(req: JournalReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    led = _ledgers.load(req.ledger_id)
    if led is None:
        raise HTTPException(status_code=404, detail="ledger not found")
    # Idempotent journal posting: a retried post with a client journal_id
    # returns the already-posted journal — never posts a second time.
    if req.journal_id and req.journal_id in led.journals:
        return {
            "correlationId": cid,
            "journalId": req.journal_id,
            "ledger": led.snapshot(),
            "deduplicated": True,
        }
    try:
        legs = [JournalLeg(l.account_id, l.direction, Money.of(l.amount, req.currency))
                for l in req.legs]
        v = led.version
        evt = led.post_journal(journal_id=req.journal_id or str(uuid.uuid4()),
                               legs=legs, narrative=req.narrative, correlation_id=cid)
        _ledgers.append(led.aggregate_id, [evt], v)
        return {"correlationId": cid, "journalId": evt.journal_id, "ledger": led.snapshot()}
    except (LedgerError, MoneyError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/v1/ledgers/{ledger_id}")
def get_ledger(ledger_id: str):
    led = _ledgers.load(ledger_id)
    if led is None:
        raise HTTPException(status_code=404, detail="ledger not found")
    return led.snapshot()


@app.get("/api/v1/ledgers/{ledger_id}/accounts/{account_id}/balance")
def get_balance(ledger_id: str, account_id: str):
    led = _ledgers.load(ledger_id)
    if led is None:
        raise HTTPException(status_code=404, detail="ledger not found")
    try:
        return {"accountId": account_id, "balance": led.balance_of(account_id).to_dict()}
    except LedgerError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/api/v1/ledgers/{ledger_id}/accounts/{account_id}/freeze")
def freeze_account(ledger_id: str, account_id: str, reason: str = Body("", embed=True),
                   x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    led = _ledgers.load(ledger_id)
    if led is None:
        raise HTTPException(status_code=404, detail="ledger not found")
    try:
        v = led.version
        evt = led.freeze_account(account_id=account_id, reason=reason, correlation_id=cid)
        _ledgers.append(led.aggregate_id, [evt], v)
        return {"correlationId": cid, "frozen": account_id}
    except LedgerError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ------------------------------------------------------------------- payments (propose-only)

@app.post("/api/v1/payments")
def draft_payment(req: PaymentDraftReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    ihash = _instruction_digest(
        {
            "amount": req.amount,
            "currency": req.currency,
            "debtor_iban": req.debtor_iban,
            "debtor_agent_bic": req.debtor_agent_bic,
            "creditor_name": req.creditor_name,
            "creditor_iban": req.creditor_iban,
            "creditor_agent_bic": req.creditor_agent_bic,
            "remittance_info": req.remittance_info,
        }
    )
    dedupe_id = (req.idempotency_key or ihash).strip()
    if _dedupe is not None:
        try:
            res = _dedupe.check(dedupe_id, ihash, channel="draft")
        except _pt.DedupeConflict as e:
            raise HTTPException(status_code=409, detail=str(e))
        if res.duplicate:
            existing_id = _draft_index.get(ihash)
            po0 = _payments.load(existing_id) if existing_id else None
            if po0 is not None:
                return {
                    "correlationId": cid,
                    "payment": po0.snapshot(),
                    "deduplicated": True,
                    "dedupe": res.as_dict(),
                }
            # Fail closed: an identical instruction was already submitted but
            # the original aggregate is not resolvable — never mint a second.
            raise HTTPException(
                status_code=409,
                detail=f"duplicate instruction {dedupe_id!r} recorded but the "
                "original payment is not resolvable — refusing to create a "
                "second draft (fail-closed)",
            )
    if ihash in _draft_index:
        existing = _payments.load(_draft_index[ihash])
        if existing is not None:
            return {
                "correlationId": cid,
                "payment": existing.snapshot(),
                "deduplicated": True,
            }
    try:
        amount = Money.of(req.amount, req.currency)
        po, evt = PaymentOrder.draft(
            amount=amount, debtor_iban=req.debtor_iban, debtor_agent_bic=req.debtor_agent_bic,
            creditor_name=req.creditor_name, creditor_iban=req.creditor_iban,
            creditor_agent_bic=req.creditor_agent_bic, remittance_info=req.remittance_info,
            correlation_id=cid)
        _payments.save_new(po.aggregate_id, [evt])
        _draft_index[ihash] = po.aggregate_id
        return {
            "correlationId": cid,
            "payment": po.snapshot(),
            "instructionHash": ihash,
        }
    except (LedgerError, MoneyError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/payments/{payment_id}/validate")
def validate_payment(payment_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    po = _payment_or_404(payment_id)
    try:
        v = po.version
        evt = po.validate(correlation_id=cid)
        _payments.append(po.aggregate_id, [evt], v)
        return {"correlationId": cid, "payment": po.snapshot()}
    except LedgerError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/payments/{payment_id}/propose")
def propose_payment(payment_id: str, x_correlation_id: Optional[str] = Header(None)):
    """Build the pacs.008 and PROPOSE for gated execution. Never executes."""
    cid = _cid(x_correlation_id)
    po = _payment_or_404(payment_id)
    # rebuild the drafted fields from the event stream to build the message
    drafted = next((e for e in _store.load(payment_id)
                    if type(e).__name__ == "PaymentDrafted"), None)
    if drafted is None or po.amount is None:
        raise HTTPException(status_code=409, detail="payment has no draft")
    # Beneficiary-destination integrity: the beneficiary fields bound into the
    # pacs.008 must be exactly the authenticated draft fields — a drifted
    # aggregate must fail closed, never be proposed under mutated destination.
    if (
        po.creditor_iban != drafted.creditor_iban
        or po.creditor_name != drafted.creditor_name
        or po.creditor_agent_bic != drafted.creditor_agent_bic
    ):
        raise HTTPException(
            status_code=409,
            detail="beneficiary destination drifted from the authenticated "
            "draft — refusing to propose (fail-closed)",
        )
    try:
        pacs008 = iso20022.build_pacs008(
            msg_id=po.uetr, uetr=po.uetr, amount=po.amount,
            debtor_name=getattr(drafted, "creditor_name", "") or "Debtor",
            debtor_iban=drafted.debtor_iban, debtor_agent_bic=drafted.debtor_agent_bic,
            creditor_name=drafted.creditor_name, creditor_iban=drafted.creditor_iban,
            creditor_agent_bic=drafted.creditor_agent_bic,
            remittance_info=drafted.remittance_info)
        v = po.version
        evt = po.propose(pacs008=pacs008, runbook_id=RUNBOOK_ID, correlation_id=cid)
        _payments.append(po.aggregate_id, [evt], v)
        return {
            "correlationId": cid, "payment": po.snapshot(),
            "executionMode": "propose-only",
            "gatedExecution": {
                "runbookId": RUNBOOK_ID,
                "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}",
                "note": "Execution requires runbook-executor + PNR preflight. "
                        "This service does not and cannot transmit or settle.",
            },
        }
    except (LedgerError, iso20022.Iso20022Error) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/v1/payments/{payment_id}")
def get_payment(payment_id: str):
    return _payment_or_404(payment_id).snapshot()


@app.get("/api/v1/payments/{payment_id}/pacs008", response_class=PlainTextResponse)
def get_pacs008(payment_id: str):
    po = _payment_or_404(payment_id)
    if not po.pacs008:
        raise HTTPException(status_code=409, detail="payment not yet proposed")
    return PlainTextResponse(po.pacs008, media_type="application/xml")


@app.get("/api/v1/payments/{payment_id}/audit")
def payment_audit(payment_id: str):
    trail = _payments.audit_trail(payment_id)
    if not trail:
        raise HTTPException(status_code=404, detail="payment not found")
    return {"paymentId": payment_id, "events": trail}


# ------------------------------------------------------------------- iso20022 utilities

@app.post("/api/v1/iso20022/validate-iban")
def validate_iban(body: Dict[str, str] = Body(...)):
    return {"iban": body.get("iban"), "valid": iso20022.validate_iban(body.get("iban", ""))}


@app.post("/api/v1/iso20022/validate-bic")
def validate_bic(body: Dict[str, str] = Body(...)):
    return {"bic": body.get("bic"), "valid": iso20022.validate_bic(body.get("bic", ""))}


@app.get("/api/v1/iso20022/uetr")
def new_uetr():
    return {"uetr": iso20022.generate_uetr()}


# ------------------------------------------------------------------- helpers

def _payment_or_404(payment_id: str) -> PaymentOrder:
    po = _payments.load(payment_id)
    if po is None:
        raise HTTPException(status_code=404, detail="payment not found")
    return po
