"""Accounting module - chart of accounts, double-entry journals, trial balance.

Journals are validated for double-entry balance (sum of debits == sum of
credits) before posting; every posting is an immutable sealed event. The trial
balance and account balances are projected live from the posted journal stream.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .core import (
    EntityStore,
    invalidate_module,
    module_health,
    read_events,
    status_breakdown,
)
from ..business_module_base import new_id, parse_payload, utc_now

router = APIRouter(prefix="/api/v1/accounting", tags=["Business Suite - Accounting"])

_ACCOUNT_TYPES = {"asset", "liability", "equity", "revenue", "expense"}
_NORMAL_DEBIT = {"asset", "expense"}  # debit increases; credit increases the rest

_ACCOUNTS = EntityStore(
    "acc_account", id_prefix="ACC", entity_key="account_id",
    created_action="ACCOUNT_CREATED", updated_action="ACCOUNT_UPDATED",
)
_JOURNAL_MODULE = "acc_journal"


class AccountCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=2, max_length=160)
    type: str = Field(..., description="asset|liability|equity|revenue|expense")
    currency: str = Field(default="ZAR", max_length=8)


class JournalLine(BaseModel):
    account_id: str
    debit: float = Field(default=0.0, ge=0)
    credit: float = Field(default=0.0, ge=0)
    memo: str = Field(default="", max_length=200)


class JournalCreate(BaseModel):
    date: str
    description: str = Field(..., min_length=2, max_length=400)
    reference: str = Field(default="", max_length=120)
    currency: str = Field(default="ZAR", max_length=8)
    lines: List[JournalLine] = Field(..., min_length=2)


def _journals(limit: int = 20000) -> List[Dict[str, Any]]:
    events = read_events(_JOURNAL_MODULE, limit=limit)
    out: List[Dict[str, Any]] = []
    for e in events:
        if (e.get("action") or "").upper() == "JOURNAL_POSTED":
            out.append(parse_payload(e.get("details", "")))
    return out


@router.get("/health")
def accounting_health() -> Dict[str, Any]:
    return module_health("acc_account", "accounting", _ACCOUNTS.count())


@router.post("/accounts")
def create_account(req: AccountCreate) -> Dict[str, Any]:
    if req.type.lower() not in _ACCOUNT_TYPES:
        raise HTTPException(status_code=422, detail=f"type must be one of {sorted(_ACCOUNT_TYPES)}")
    data = req.model_dump()
    data["type"] = req.type.lower()
    return _ACCOUNTS.create(data)


@router.get("/accounts")
def list_accounts(type: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _ACCOUNTS.list(filters={"type": type})
    return {"total": len(items), "accounts": items}


@router.post("/journals")
def post_journal(req: JournalCreate) -> Dict[str, Any]:
    accounts = _ACCOUNTS.project()
    debit_total = round(sum(l.debit for l in req.lines), 2)
    credit_total = round(sum(l.credit for l in req.lines), 2)
    if debit_total != credit_total:
        raise HTTPException(
            status_code=422,
            detail=f"unbalanced journal: debits {debit_total} != credits {credit_total}",
        )
    if debit_total == 0:
        raise HTTPException(status_code=422, detail="journal total cannot be zero")
    for l in req.lines:
        if l.account_id not in accounts:
            raise HTTPException(status_code=422, detail=f"unknown account: {l.account_id}")
        if l.debit > 0 and l.credit > 0:
            raise HTTPException(status_code=422, detail="a line cannot be both debit and credit")

    journal_id = new_id("JNL")
    journal = {
        "journal_id": journal_id, "date": req.date, "description": req.description,
        "reference": req.reference, "currency": req.currency,
        "lines": [l.model_dump() for l in req.lines],
        "debit_total": debit_total, "credit_total": credit_total,
        "status": "posted", "posted_at": utc_now(),
    }
    delivery = EntityStore(
        _JOURNAL_MODULE, id_prefix="JNL", entity_key="journal_id",
        created_action="JOURNAL_POSTED", updated_action="JOURNAL_AMENDED",
    ).publisher.publish("JOURNAL_POSTED", journal_id, journal, seal=True, alert=True)
    # Invalidate the journal read cache so trial balance reflects this posting at once.
    invalidate_module(_JOURNAL_MODULE)
    journal["_delivery"] = delivery
    return journal


@router.get("/journals")
def list_journals() -> Dict[str, Any]:
    items = _journals()
    items.sort(key=lambda j: j.get("posted_at", ""), reverse=True)
    return {"total": len(items), "journals": items}


def _balances() -> Dict[str, Dict[str, Any]]:
    accounts = _ACCOUNTS.project()
    balances: Dict[str, Dict[str, Any]] = {
        aid: {**a, "debit": 0.0, "credit": 0.0, "balance": 0.0} for aid, a in accounts.items()
    }
    for j in _journals():
        for line in j.get("lines", []):
            aid = line.get("account_id")
            if aid not in balances:
                continue
            balances[aid]["debit"] = round(balances[aid]["debit"] + float(line.get("debit", 0)), 2)
            balances[aid]["credit"] = round(balances[aid]["credit"] + float(line.get("credit", 0)), 2)
    for aid, b in balances.items():
        normal_debit = b.get("type") in _NORMAL_DEBIT
        net = b["debit"] - b["credit"]
        b["balance"] = round(net if normal_debit else -net, 2)
    return balances


@router.get("/trial-balance")
def trial_balance() -> Dict[str, Any]:
    balances = list(_balances().values())
    total_debit = round(sum(b["debit"] for b in balances), 2)
    total_credit = round(sum(b["credit"] for b in balances), 2)
    return {
        "accounts": balances,
        "total_debit": total_debit,
        "total_credit": total_credit,
        "balanced": total_debit == total_credit,
        "timestamp": utc_now(),
    }


@router.get("/dashboard")
def accounting_dashboard() -> Dict[str, Any]:
    balances = _balances()
    by_type: Dict[str, float] = {}
    for b in balances.values():
        t = b.get("type", "unknown")
        by_type[t] = round(by_type.get(t, 0.0) + b["balance"], 2)
    journals = _journals()
    return {
        "accounts_total": len(balances),
        "accounts_by_type": status_breakdown(list(balances.values()), "type"),
        "balance_by_type": by_type,
        "journals_total": len(journals),
        "posted_value": round(sum(j.get("debit_total", 0) for j in journals), 2),
        "timestamp": utc_now(),
    }
