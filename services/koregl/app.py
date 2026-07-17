"""KoreGL — HTTP surface (FastAPI).

Exposes a double-entry general ledger. Journal posting is internal bookkeeping
(always balanced); the only externally-consequential action — the financial
period close — is propose-only and gated:

  Accounts .. open / post debit / post credit / archive / get + audit.
  Journals .. create (balanced) / post (applies lines to accounts) / reverse /
      get + audit.
  Periods ... open / PROPOSE close (gated) / mark closed / get + audit.
  Trial balance ... GET aggregate debits/credits (asserts the ledger balances).

DOCTRINE — nothing moves external value. An open period reaches CLOSE_PROPOSED
and STOPS; the financial close is a gated runbook-executor action (CONFIRM
RUNBOOK EXECUTION + PNR preflight). All money is exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import threading
import uuid
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))

from domain import (  # noqa: E402
    Account,
    AccountingPeriod,
    GlError,
    JournalEntry,
)
from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from ledger import LedgerError, trial_balance  # noqa: E402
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
SERVICE = "koregl"
CLOSE_RUNBOOK = "RB-GL-PERIOD-CLOSE-001"

app = FastAPI(title="KoreGL", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_accounts = Repository(_store, _publisher, Account.rehydrate)
_journals = Repository(_store, _publisher, JournalEntry.rehydrate)
_periods = Repository(_store, _publisher, AccountingPeriod.rehydrate)

# In-memory registry of account ids for trial-balance aggregation.
_account_ids: "set[str]" = set()
_registry_lock = threading.RLock()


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
        "runbooks": [CLOSE_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class OpenAccountReq(BaseModel):
    code: str
    name: str
    account_type: str
    currency: str


class ReasonReq(BaseModel):
    reason: str = ""


class JournalLineReq(BaseModel):
    account_id: str
    side: str
    amount: MoneyReq


class CreateJournalReq(BaseModel):
    period_id: str
    currency: str
    description: str = ""
    lines: List[JournalLineReq]


class OpenPeriodReq(BaseModel):
    name: str
    currency: str


class ClosedReq(BaseModel):
    close_reference: str


# ================================================================= accounts


def _account_or_404(aid: str) -> Account:
    a = _accounts.load(aid)
    if a is None:
        raise HTTPException(status_code=404, detail="account not found")
    return a


@app.post("/api/v1/accounts")
def open_account(
    req: OpenAccountReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        acct, evt = Account.open(
            code=req.code,
            name=req.name,
            account_type=req.account_type,
            currency=req.currency,
            correlation_id=cid,
        )
    except GlError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _accounts.save_new(acct.aggregate_id, [evt])
    with _registry_lock:
        _account_ids.add(acct.aggregate_id)
    return acct.snapshot()


@app.post("/api/v1/accounts/{account_id}/archive")
def archive_account(
    account_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_account(
        account_id, "archive", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/accounts/{account_id}")
def get_account(account_id: str) -> Dict[str, Any]:
    return _account_or_404(account_id).snapshot()


@app.get("/api/v1/accounts/{account_id}/audit")
def account_audit(account_id: str) -> Dict[str, Any]:
    _account_or_404(account_id)
    return {"accountId": account_id, "events": _accounts.audit_trail(account_id)}


def _mutate_account(
    account_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    acct = _account_or_404(account_id)
    version = acct.version
    try:
        evt = getattr(acct, command)(correlation_id=cid, **kwargs)
        _accounts.append(account_id, [evt], version)
    except (GlError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return acct.snapshot()


# ================================================================= journals


def _journal_or_404(jid: str) -> JournalEntry:
    j = _journals.load(jid)
    if j is None:
        raise HTTPException(status_code=404, detail="journal not found")
    return j


@app.post("/api/v1/journals")
def create_journal(
    req: CreateJournalReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    lines = [
        {
            "account_id": ln.account_id,
            "side": ln.side,
            "amount": _money(ln.amount.amount, ln.amount.currency).to_dict(),
        }
        for ln in req.lines
    ]
    try:
        je, evt = JournalEntry.create(
            period_id=req.period_id,
            currency=req.currency,
            description=req.description,
            lines=lines,
            correlation_id=cid,
        )
    except GlError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _journals.save_new(je.aggregate_id, [evt])
    return je.snapshot()


@app.post("/api/v1/journals/{journal_id}/post")
def post_journal(
    journal_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    je = _journal_or_404(journal_id)
    # Pre-flight: every referenced account must exist and match currency.
    for ln in je.lines:
        acct = _accounts.load(ln["account_id"])
        if acct is None:
            raise HTTPException(
                status_code=409, detail=f"account {ln['account_id']} not found"
            )
        if acct.currency != je.currency:
            raise HTTPException(
                status_code=409,
                detail=f"account {ln['account_id']} currency != journal currency",
            )
    version = je.version
    try:
        evt = je.post(correlation_id=cid)
        _journals.append(journal_id, [evt], version)
    except (GlError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    # Apply each balanced line to its account (internal bookkeeping).
    for ln in je.lines:
        acct = _accounts.load(ln["account_id"])
        amount = Money.from_dict(ln["amount"])
        acct_version = acct.version  # type: ignore[union-attr]
        if ln["side"] == "debit":
            aevt = acct.post_debit(  # type: ignore[union-attr]
                amount=amount, journal_id=journal_id, correlation_id=cid
            )
        else:
            aevt = acct.post_credit(  # type: ignore[union-attr]
                amount=amount, journal_id=journal_id, correlation_id=cid
            )
        _accounts.append(ln["account_id"], [aevt], acct_version)
    return je.snapshot()


@app.post("/api/v1/journals/{journal_id}/reverse")
def reverse_journal(
    journal_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_journal(
        journal_id, "reverse", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/journals/{journal_id}")
def get_journal(journal_id: str) -> Dict[str, Any]:
    return _journal_or_404(journal_id).snapshot()


@app.get("/api/v1/journals/{journal_id}/audit")
def journal_audit(journal_id: str) -> Dict[str, Any]:
    _journal_or_404(journal_id)
    return {"journalId": journal_id, "events": _journals.audit_trail(journal_id)}


def _mutate_journal(
    journal_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    je = _journal_or_404(journal_id)
    version = je.version
    try:
        evt = getattr(je, command)(correlation_id=cid, **kwargs)
        _journals.append(journal_id, [evt], version)
    except (GlError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return je.snapshot()


# ================================================================= periods


def _period_or_404(pid: str) -> AccountingPeriod:
    p = _periods.load(pid)
    if p is None:
        raise HTTPException(status_code=404, detail="period not found")
    return p


@app.post("/api/v1/periods")
def open_period(
    req: OpenPeriodReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        p, evt = AccountingPeriod.open(
            name=req.name, currency=req.currency, correlation_id=cid
        )
    except GlError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _periods.save_new(p.aggregate_id, [evt])
    return p.snapshot()


@app.post("/api/v1/periods/{period_id}/propose-close")
def propose_close(
    period_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_period(
        period_id, "propose_close", _cid(x_correlation_id), runbook_id=CLOSE_RUNBOOK
    )
    snap["gatedExecution"] = _gate(
        CLOSE_RUNBOOK,
        "Period close is not executed here — confirm the runbook to close the books.",
    )
    return snap


@app.post("/api/v1/periods/{period_id}/closed")
def mark_closed(
    period_id: str, req: ClosedReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_period(
        period_id,
        "mark_closed",
        _cid(x_correlation_id),
        close_reference=req.close_reference,
    )


@app.get("/api/v1/periods/{period_id}")
def get_period(period_id: str) -> Dict[str, Any]:
    return _period_or_404(period_id).snapshot()


@app.get("/api/v1/periods/{period_id}/audit")
def period_audit(period_id: str) -> Dict[str, Any]:
    _period_or_404(period_id)
    return {"periodId": period_id, "events": _periods.audit_trail(period_id)}


def _mutate_period(
    period_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    p = _period_or_404(period_id)
    version = p.version
    try:
        evt = getattr(p, command)(correlation_id=cid, **kwargs)
        _periods.append(period_id, [evt], version)
    except (GlError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return p.snapshot()


# ================================================================= trial balance


@app.get("/api/v1/trial-balance")
def get_trial_balance(currency: str) -> Dict[str, Any]:
    cur = currency.upper()
    accounts: List[Dict[str, Any]] = []
    lines: List[Dict[str, Any]] = []
    with _registry_lock:
        ids = list(_account_ids)
    for aid in ids:
        acct = _accounts.load(aid)
        if acct is None or acct.currency != cur:
            continue
        accounts.append({"debit": acct.debit_total, "credit": acct.credit_total})
        lines.append(
            {
                "accountId": aid,
                "code": acct.code,
                "debit": acct.debit_total.to_dict(),
                "credit": acct.credit_total.to_dict(),
                "balance": acct.balance().to_dict(),
            }
        )
    try:
        summary = trial_balance(accounts, cur)
    except LedgerError as exc:
        # A ledger that does not balance is an integrity failure — surface it.
        emit_error(
            "compliance",
            "TRIAL_BALANCE_UNBALANCED",
            str(exc),
            correlation_id="trial-balance",
            severity="CRITICAL",
        )
        raise HTTPException(status_code=409, detail=str(exc))
    return {"currency": cur, "accounts": lines, **summary}
