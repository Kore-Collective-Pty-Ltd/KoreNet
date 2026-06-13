"""BoFA treasury internal journal entry stubs (hardcoded T+0 local book transfer).

Endpoints consumed by execute_bofa_treasury_100k_usd_mlg_iolta_journal_entry_t0.py:
  POST /api/v1/treasury/journal-entry
  POST /api/treasury/journal/log
  POST /api/v1/bofa/journal-entry   (bank connector surface)
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Body

# Hardcoded BoFA treasury -> MLG IOLTA corridor (Kore Collective legal fees)
BOFA_TREASURY_ACCOUNT = "4881349780280985"
BOFA_TREASURY_VAULT = "BOFA-KORECOLLECTIVE-TREASURY-001"
MLG_IOLTA_ACCOUNT = "138135116634"
MLG_IOLTA_NAME = "Media Law Group IOLTA"
DEFAULT_AMOUNT_USD = 100_000.00
DEFAULT_CURRENCY = "USD"

_journal_store: List[Dict[str, Any]] = []


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _posting_reference() -> str:
    return (
        f"BOFA-GL-{datetime.now(timezone.utc).strftime('%Y%m%d')}-"
        f"{uuid.uuid4().hex[:10].upper()}"
    )


def _stub_journal_response(body: Dict[str, Any], *, channel: str) -> Dict[str, Any]:
    journal_id = str(
        body.get("journalId")
        or body.get("journal_id")
        or f"JNL-BOA-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-"
        f"{uuid.uuid4().hex[:8].upper()}"
    )
    kore_id = str(body.get("koreId") or body.get("kore_id") or "")
    uetr = str(body.get("uetr") or uuid.uuid4())
    amount_raw = body.get("amount", DEFAULT_AMOUNT_USD)
    try:
        amount = float(amount_raw)
    except (TypeError, ValueError):
        amount = DEFAULT_AMOUNT_USD

    record: Dict[str, Any] = {
        "success": True,
        "status": "EXECUTED",
        "http_status": 200,
        "httpStatus": 200,
        "mode": "stub_hardcoded",
        "channel": channel,
        "journalId": journal_id,
        "journalType": body.get("journalType") or "INTERNAL_BANK_JOURNAL_ENTRY",
        "postingReference": _posting_reference(),
        "confirmationNumber": f"OWD{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        f"{uuid.uuid4().hex[:6].upper()}",
        "settlementPrimitive": "JOURNAL_ENTRY",
        "transferType": body.get("transferType") or "INTERNAL_BANK_JOURNAL",
        "rail": body.get("rail") or "LOCAL_BOOK",
        "settlement": body.get("settlement") or "T+0",
        "amount": amount,
        "currency": body.get("currency") or DEFAULT_CURRENCY,
        "sourceAccount": body.get("sourceAccount") or BOFA_TREASURY_ACCOUNT,
        "sourceAccountHolder": body.get("sourceAccountHolder") or "KORE COLLECTIVE PTY LTD",
        "sourceVaultId": body.get("sourceVaultId") or BOFA_TREASURY_VAULT,
        "destinationAccount": body.get("destinationAccount") or MLG_IOLTA_ACCOUNT,
        "destinationAccountHolder": body.get("destinationAccountHolder") or MLG_IOLTA_NAME,
        "purposeCode": body.get("purposeCode") or "1008",
        "purpose": body.get("purpose") or "Legal Fees",
        "reference": body.get("reference") or "Kore Collective",
        "ioltaDesignation": bool(body.get("ioltaDesignation", True)),
        "clearanceLevel": body.get("clearanceLevel") or "PRIORITY_EXPEDITED",
        "priority": body.get("priority") or "PRIORITY",
        "koreId": kore_id,
        "uetr": uetr,
        "trn": body.get("trn"),
        "gfoSession": body.get("gfoSession"),
        "sovereignMode": bool(body.get("sovereignMode", True)),
        "postedAt": _now_iso(),
        "valueDate": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "postedBy": "Bank of America Treasury Services - Internal Book Transfer (STUB)",
        "beneficiaryCreditStatus": "SPENDABLE",
        "ledgerState": "SETTLED",
    }
    _journal_store.append(record)
    return record


def _stub_journal_log(body: Dict[str, Any]) -> Dict[str, Any]:
    entry = _stub_journal_response(body, channel="treasury_journal_log")
    entry["logStatus"] = "LOGGED"
    entry["transferId"] = body.get("transferId") or entry["journalId"]
    entry["type"] = body.get("type") or "INTERNAL_BANK_JOURNAL_ENTRY"
    return entry


v1_treasury_router = APIRouter(prefix="/api/v1/treasury", tags=["BoFA Treasury Journal"])


@v1_treasury_router.post("/journal-entry")
async def treasury_journal_entry(body: Dict[str, Any] = Body(default_factory=dict)) -> Dict[str, Any]:
    return _stub_journal_response(body, channel="treasury_api")


treasury_log_router = APIRouter(prefix="/api/treasury", tags=["Treasury Journal Log"])


@treasury_log_router.post("/journal/log")
async def treasury_journal_log(body: Dict[str, Any] = Body(default_factory=dict)) -> Dict[str, Any]:
    return _stub_journal_log(body)


@treasury_log_router.get("/journal/log")
async def treasury_journal_log_list() -> Dict[str, Any]:
    return {
        "success": True,
        "entries": list(_journal_store),
        "count": len(_journal_store),
        "timestamp": _now_iso(),
    }


bofa_connector_router = APIRouter(prefix="/api/v1", tags=["BoFA Bank Connector"])


@bofa_connector_router.post("/bofa/journal-entry")
async def bofa_connector_journal_entry(
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    resp = _stub_journal_response(body, channel="bank_connector")
    resp["connector"] = "BOFA"
    resp["connectorStatus"] = "ACKNOWLEDGED"
    return resp


@bofa_connector_router.get("/bofa/journal-entry/health")
async def bofa_connector_health() -> Dict[str, Any]:
    return {"ready": True, "connector": "BOFA", "mode": "stub_hardcoded", "timestamp": _now_iso()}


@bofa_connector_router.post("/transfers/execute")
async def orchestrator_transfers_execute_stub(
    body: Dict[str, Any] = Body(default_factory=dict),
) -> Dict[str, Any]:
    """Orchestrator-compatible stub (same host as bank connector in local dev)."""
    resp = _stub_journal_response(body, channel="orchestrator")
    resp["orchestratorWorkflow"] = "COMPLETE"
    resp["escrowReleased"] = True
    resp["gpiStatus"] = "ACSC"
    resp["service"] = "KoreOrchestrator"
    return resp


router = APIRouter()
router.include_router(v1_treasury_router)
router.include_router(treasury_log_router)
router.include_router(bofa_connector_router)
