"""Neobank module - accounts, balances, transfers and cards on the unified API.

A sovereign neobank operations facade: accounts hold a live balance projected
from an immutable ledger-entry stream; transfers post a debit + credit pair
atomically (balance-checked, fail-gated, sealed) and fan out to the Service Bus.
Cards can be issued and frozen. This complements the standalone MorrisonBank
portal by exposing neobank operations inside the single KoreNet API + Swagger.

Note: this module manages neobank *operations* ledgering; it never executes or
reverses external settlements - those remain gated behind the runbook executor.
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
from ..business_module_base import (
    get_fabric_db,
    new_id,
    parse_payload,
    utc_now,
)

router = APIRouter(prefix="/api/v1/neobank", tags=["Business Suite - Neobank"])

_ACCOUNTS = EntityStore(
    "neobank_account", id_prefix="NBA", entity_key="account_id",
    created_action="ACCOUNT_OPENED", updated_action="ACCOUNT_UPDATED",
    deleted_action="ACCOUNT_CLOSED",
)
_CARDS = EntityStore(
    "neobank_card", id_prefix="NBC", entity_key="card_id",
    created_action="CARD_ISSUED", updated_action="CARD_UPDATED",
)
_LEDGER_MODULE = "neobank_ledger"


class AccountOpen(BaseModel):
    holder: str = Field(..., min_length=2, max_length=200)
    account_type: str = Field(default="current", description="current|savings|business")
    currency: str = Field(default="ZAR", max_length=8)
    opening_balance: float = Field(default=0.0, ge=0)


class Transfer(BaseModel):
    from_account_id: str
    to_account_id: str
    amount: float = Field(..., gt=0)
    reference: str = Field(default="", max_length=200)


class Deposit(BaseModel):
    amount: float = Field(..., gt=0)
    source: str = Field(default="external", max_length=120)
    reference: str = Field(default="", max_length=200)


class CardIssue(BaseModel):
    account_id: str
    cardholder: str = Field(..., min_length=2, max_length=200)
    card_type: str = Field(default="virtual", description="virtual|physical")
    network: str = Field(default="KORE", max_length=16)


def _ledger_entries(account_id: Optional[str] = None, *, fresh: bool = False) -> List[Dict[str, Any]]:
    events = read_events(_LEDGER_MODULE, fresh=fresh)
    out: List[Dict[str, Any]] = []
    for e in events:
        if (e.get("action") or "").upper() != "LEDGER_ENTRY":
            continue
        payload = parse_payload(e.get("details", ""))
        if account_id and payload.get("account_id") != account_id:
            continue
        out.append(payload)
    return out


def _balance(account_id: str, *, fresh: bool = False) -> float:
    bal = 0.0
    for entry in _ledger_entries(account_id, fresh=fresh):
        bal += float(entry.get("credit", 0)) - float(entry.get("debit", 0))
    return round(bal, 2)


def _post_ledger(account_id: str, *, debit: float = 0.0, credit: float = 0.0,
                 kind: str = "", counterparty: str = "", reference: str = "") -> str:
    entry = {
        "entry_id": new_id("LED"), "account_id": account_id,
        "debit": round(debit, 2), "credit": round(credit, 2), "kind": kind,
        "counterparty": counterparty, "reference": reference, "at": utc_now(),
    }
    audit_id = get_fabric_db().save_audit(
        action="LEDGER_ENTRY", entity_id=account_id,
        details=__import__("json").dumps(entry, default=str), module=_LEDGER_MODULE,
    )
    # Invalidate the ledger read cache so balances reflect this posting at once.
    invalidate_module(_LEDGER_MODULE)
    return audit_id


@router.get("/health")
def neobank_health() -> Dict[str, Any]:
    return module_health("neobank_account", "neobank", _ACCOUNTS.count())


@router.post("/accounts")
def open_account(req: AccountOpen) -> Dict[str, Any]:
    data = req.model_dump()
    data["status"] = "active"
    account = _ACCOUNTS.create(data, alert=True)
    if req.opening_balance > 0:
        _post_ledger(account["account_id"], credit=req.opening_balance,
                     kind="opening_balance", reference="account-open")
    account["balance"] = _balance(account["account_id"])
    return account


@router.get("/accounts")
def list_accounts(status: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _ACCOUNTS.list(filters={"status": status})
    for a in items:
        a["balance"] = _balance(a["account_id"])
    return {"total": len(items), "accounts": items}


@router.get("/accounts/{account_id}")
def get_account(account_id: str) -> Dict[str, Any]:
    account = _ACCOUNTS.get(account_id)
    account["balance"] = _balance(account_id)
    return account


@router.post("/accounts/{account_id}/deposit")
def deposit(account_id: str, req: Deposit) -> Dict[str, Any]:
    _ACCOUNTS.get(account_id)
    _post_ledger(account_id, credit=req.amount, kind="deposit",
                 counterparty=req.source, reference=req.reference)
    return {"account_id": account_id, "balance": _balance(account_id), "posted": req.amount}


@router.post("/transfers")
def transfer(req: Transfer) -> Dict[str, Any]:
    if req.from_account_id == req.to_account_id:
        raise HTTPException(status_code=422, detail="from and to accounts must differ")
    src = _ACCOUNTS.get(req.from_account_id)
    dst = _ACCOUNTS.get(req.to_account_id)
    if src.get("currency") != dst.get("currency"):
        raise HTTPException(status_code=422, detail="cross-currency transfer not supported here")
    # Fresh (cache-bypassing) balance read: a stale cache must never authorise an overdraft.
    if _balance(req.from_account_id, fresh=True) < req.amount:
        raise HTTPException(status_code=409, detail="insufficient funds")

    transfer_id = new_id("NBT")
    _post_ledger(req.from_account_id, debit=req.amount, kind="transfer_out",
                 counterparty=req.to_account_id, reference=req.reference or transfer_id)
    _post_ledger(req.to_account_id, credit=req.amount, kind="transfer_in",
                 counterparty=req.from_account_id, reference=req.reference or transfer_id)
    delivery = _ACCOUNTS.publisher.publish("NEOBANK_TRANSFER", transfer_id, {
        "transfer_id": transfer_id, "from_account_id": req.from_account_id,
        "to_account_id": req.to_account_id, "amount": req.amount,
        "currency": src.get("currency"), "reference": req.reference, "at": utc_now(),
    }, seal=True, alert=req.amount >= 100000)
    return {
        "transfer_id": transfer_id, "amount": req.amount, "currency": src.get("currency"),
        "from_balance": _balance(req.from_account_id),
        "to_balance": _balance(req.to_account_id), "_delivery": delivery,
    }


@router.get("/accounts/{account_id}/transactions")
def list_transactions(account_id: str) -> Dict[str, Any]:
    _ACCOUNTS.get(account_id)
    entries = _ledger_entries(account_id)
    entries.sort(key=lambda e: e.get("at", ""), reverse=True)
    return {"account_id": account_id, "balance": _balance(account_id),
            "total": len(entries), "transactions": entries}


@router.post("/cards")
def issue_card(req: CardIssue) -> Dict[str, Any]:
    _ACCOUNTS.get(req.account_id)
    data = req.model_dump()
    data.update({"status": "active", "last4": new_id("")[-4:]})
    return _CARDS.create(data, alert=True)


@router.get("/cards")
def list_cards(account_id: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    items = _CARDS.list(filters={"account_id": account_id})
    return {"total": len(items), "cards": items}


@router.post("/cards/{card_id}/freeze")
def freeze_card(card_id: str, frozen: bool = Query(default=True)) -> Dict[str, Any]:
    return _CARDS.update(card_id, {"status": "frozen" if frozen else "active"})


@router.get("/dashboard")
def neobank_dashboard() -> Dict[str, Any]:
    accounts = _ACCOUNTS.list()
    total_balance = round(sum(_balance(a["account_id"]) for a in accounts), 2)
    cards = _CARDS.list()
    return {
        "accounts_total": len(accounts),
        "accounts_by_type": status_breakdown(accounts, "account_type"),
        "total_balance_on_book": total_balance,
        "cards_total": len(cards),
        "cards_by_status": status_breakdown(cards),
        "ledger_entries": len(_ledger_entries()),
        "timestamp": utc_now(),
    }
