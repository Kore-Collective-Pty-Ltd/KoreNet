"""KoreCustody — HTTP surface (FastAPI).

Exposes three bounded contexts, all propose-only for outbound movement:

  Asset registry ....... register (real ISO 6166 ISIN check) / verify / suspend /
      reactivate + audit.
  Custody accounts ..... open / activate / credit holding (settled receipt) /
      PROPOSE debit (gated delivery out) / suspend / reactivate / close + audit.
  Settlement ........... create (DvP/FoP, T+2) / match / PROPOSE settlement
      (gated) / cancel / reject + audit.

DOCTRINE — nothing executes asset or value movement. Delivering assets out and
settling instructions reach a PROPOSED state and STOP; the actual movement is a
gated runbook-executor action (CONFIRM RUNBOOK EXECUTION + PNR preflight).
Quantities and cash are exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# credit/propose-debit/settlement transitions are internal outcomes that
# advance workflow — each is preceded by a durable InternalOutcomeDecision.
# settlement_reference on a credit is a caller-supplied claim, never rail
# settlement or beneficiary-credit evidence: canonicalEvidenceClass stays
# null on every payment-adjacent response.
_shared_dir = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "shared")
)
if _shared_dir not in sys.path:
    sys.path.insert(0, _shared_dir)
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - shared not shipped in image
    _tw = None

from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from domain import (
    AssetInstrument,
    CustodyAccount,
    CustodyError,  # noqa: E402
    SettlementInstruction,
)
from money import Money, MoneyError  # noqa: E402
from store import (
    ConcurrencyError,
    EventPublisher,
    EventStore,  # noqa: E402
    Repository,
    emit_error,
)

VERSION = "1.0.0"
SERVICE = "korecustody"
DEBIT_RUNBOOK = "RB-CUSTODY-DEBIT-001"
SETTLE_RUNBOOK = "RB-CUSTODY-SETTLE-001"

app = FastAPI(title="KoreCustody", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_assets = Repository(_store, _publisher, AssetInstrument.rehydrate)
_accounts = Repository(_store, _publisher, CustodyAccount.rehydrate)
_instructions = Repository(_store, _publisher, SettlementInstruction.rehydrate)

# Durable internal-outcome decisions (KORECUSTODY_DECISION_LOG_PATH; in-memory
# only when unset/unavailable). Internal opinions — never settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KORECUSTODY_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:korecustody",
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


def _parse_date(s: str, label: str) -> date:
    try:
        return date.fromisoformat(s)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=400, detail=f"invalid {label} (expected YYYY-MM-DD): {s!r}"
        )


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
        "runbooks": [DEBIT_RUNBOOK, SETTLE_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class RegisterAssetReq(BaseModel):
    isin: str
    name: str
    asset_class: str
    currency: str
    country: str = ""


class ReasonReq(BaseModel):
    reason: str = ""


class OpenAccountReq(BaseModel):
    owner: str
    custodian_bic: str
    base_currency: str


class CreditReq(BaseModel):
    isin: str
    quantity: str
    settlement_reference: str = ""


class DebitReq(BaseModel):
    isin: str
    quantity: str


class CreateInstructionReq(BaseModel):
    account_id: str
    isin: str
    quantity: str
    direction: str
    settlement_type: str
    trade_date: str
    cash_amount: Optional[MoneyReq] = None
    counterparty: str = ""


class MatchReq(BaseModel):
    external_reference: str = ""


# ================================================================= assets


def _asset_or_404(asset_id: str) -> AssetInstrument:
    a = _assets.load(asset_id)
    if a is None:
        raise HTTPException(status_code=404, detail="asset not found")
    return a


@app.post("/api/v1/assets")
def register_asset(
    req: RegisterAssetReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        asset, evt = AssetInstrument.register(
            isin=req.isin,
            name=req.name,
            asset_class=req.asset_class,
            currency=req.currency,
            country=req.country,
            correlation_id=cid,
        )
    except CustodyError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if _assets.load(asset.aggregate_id) is not None:
        raise HTTPException(status_code=409, detail="asset already registered")
    _assets.save_new(asset.aggregate_id, [evt])
    return asset.snapshot()


@app.post("/api/v1/assets/{asset_id}/verify")
def verify_asset(
    asset_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_asset(asset_id, "verify", _cid(x_correlation_id))


@app.post("/api/v1/assets/{asset_id}/suspend")
def suspend_asset(
    asset_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_asset(asset_id, "suspend", _cid(x_correlation_id), reason=req.reason)


@app.post("/api/v1/assets/{asset_id}/reactivate")
def reactivate_asset(
    asset_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_asset(asset_id, "reactivate", _cid(x_correlation_id))


@app.get("/api/v1/assets/{asset_id}")
def get_asset(asset_id: str) -> Dict[str, Any]:
    return _asset_or_404(asset_id).snapshot()


@app.get("/api/v1/assets/{asset_id}/audit")
def asset_audit(asset_id: str) -> Dict[str, Any]:
    _asset_or_404(asset_id)
    return {"assetId": asset_id, "events": _assets.audit_trail(asset_id)}


def _mutate_asset(
    asset_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    asset = _asset_or_404(asset_id)
    version = asset.version
    try:
        evt = getattr(asset, command)(correlation_id=cid, **kwargs)
        _assets.append(asset_id, [evt], version)
    except (CustodyError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return asset.snapshot()


# ================================================================= accounts


def _account_or_404(account_id: str) -> CustodyAccount:
    a = _accounts.load(account_id)
    if a is None:
        raise HTTPException(status_code=404, detail="account not found")
    return a


@app.post("/api/v1/accounts")
def open_account(
    req: OpenAccountReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        acct, evt = CustodyAccount.open(
            owner=req.owner,
            custodian_bic=req.custodian_bic,
            base_currency=req.base_currency,
            correlation_id=cid,
        )
    except CustodyError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _accounts.save_new(acct.aggregate_id, [evt])
    return acct.snapshot()


@app.post("/api/v1/accounts/{account_id}/activate")
def activate_account(
    account_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_account(account_id, "activate", _cid(x_correlation_id))


@app.post("/api/v1/accounts/{account_id}/credit")
def credit_holding(
    account_id: str, req: CreditReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_account(
        account_id,
        "credit_holding",
        _cid(x_correlation_id),
        isin=req.isin,
        quantity=req.quantity,
        settlement_reference=req.settlement_reference,
    )
    # settlement_reference is a caller-supplied claim that settlement
    # occurred — this service never verifies rail settlement or beneficiary
    # credit, so the honest label is null and the decision is recorded as an
    # internal accept-for-purpose, not a settlement verdict.
    _record_decision(
        scope=f"korecustody:account:{account_id}",
        decision="accept_for_purpose",
        rule_id="custody.credit-holding",
        evidence_ref=req.settlement_reference or "unspecified",
        next_action="verify settlement evidence via korerecon before treating as settled receipt",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "credited holding is an internal claim against caller-supplied "
        "settlement reference — not verified settlement or beneficiary "
        "credit evidence"
    )
    return snap


@app.post("/api/v1/accounts/{account_id}/propose-debit")
def propose_debit(
    account_id: str, req: DebitReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    snap = _mutate_account(
        account_id,
        "propose_debit",
        cid,
        isin=req.isin,
        quantity=req.quantity,
        runbook_id=DEBIT_RUNBOOK,
    )
    _record_decision(
        scope=f"korecustody:account:{account_id}",
        decision="accept_for_purpose",
        rule_id="custody.propose-debit",
        evidence_ref=DEBIT_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before delivery",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        DEBIT_RUNBOOK,
        "Asset delivery out is not executed here — confirm the runbook to deliver.",
    )
    return snap


@app.post("/api/v1/accounts/{account_id}/suspend")
def suspend_account(
    account_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_account(
        account_id, "suspend", _cid(x_correlation_id), reason=req.reason
    )


@app.post("/api/v1/accounts/{account_id}/reactivate")
def reactivate_account(
    account_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_account(account_id, "reactivate", _cid(x_correlation_id))


@app.post("/api/v1/accounts/{account_id}/close")
def close_account(
    account_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_account(
        account_id, "close", _cid(x_correlation_id), reason=req.reason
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
    except (CustodyError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return acct.snapshot()


# ================================================================= settlement instructions


def _instruction_or_404(instruction_id: str) -> SettlementInstruction:
    i = _instructions.load(instruction_id)
    if i is None:
        raise HTTPException(status_code=404, detail="instruction not found")
    return i


@app.post("/api/v1/instructions")
def create_instruction(
    req: CreateInstructionReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    trade_date = _parse_date(req.trade_date, "trade_date")
    cash = (
        _money(req.cash_amount.amount, req.cash_amount.currency)
        if req.cash_amount
        else None
    )
    try:
        inst, evt = SettlementInstruction.create(
            account_id=req.account_id,
            isin=req.isin,
            quantity=req.quantity,
            direction=req.direction,
            settlement_type=req.settlement_type,
            trade_date=trade_date,
            cash_amount=cash,
            counterparty=req.counterparty,
            correlation_id=cid,
        )
    except CustodyError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _instructions.save_new(inst.aggregate_id, [evt])
    return inst.snapshot()


@app.post("/api/v1/instructions/{instruction_id}/match")
def match_instruction(
    instruction_id: str, req: MatchReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_instruction(
        instruction_id,
        "match",
        _cid(x_correlation_id),
        external_reference=req.external_reference,
    )
    _record_decision(
        scope=f"korecustody:instruction:{instruction_id}",
        decision="accept_for_purpose",
        rule_id="custody.match-instruction",
        evidence_ref=req.external_reference or "unspecified",
        next_action="confirm external reference against rail evidence",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "instruction match is an internal claim against caller-supplied "
        "external reference — not verified settlement evidence"
    )
    return snap


@app.post("/api/v1/instructions/{instruction_id}/propose-settlement")
def propose_instruction_settlement(
    instruction_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    snap = _mutate_instruction(
        instruction_id, "propose_settlement", cid, runbook_id=SETTLE_RUNBOOK
    )
    _record_decision(
        scope=f"korecustody:instruction:{instruction_id}",
        decision="accept_for_purpose",
        rule_id="custody.propose-settlement",
        evidence_ref=SETTLE_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before settlement",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        SETTLE_RUNBOOK,
        "Settlement is not executed here — confirm the runbook to settle.",
    )
    return snap


@app.post("/api/v1/instructions/{instruction_id}/cancel")
def cancel_instruction(
    instruction_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_instruction(
        instruction_id, "cancel", _cid(x_correlation_id), reason=req.reason
    )


@app.post("/api/v1/instructions/{instruction_id}/reject")
def reject_instruction(
    instruction_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_instruction(
        instruction_id, "reject", _cid(x_correlation_id), reason=req.reason
    )


@app.get("/api/v1/instructions/{instruction_id}")
def get_instruction(instruction_id: str) -> Dict[str, Any]:
    return _instruction_or_404(instruction_id).snapshot()


@app.get("/api/v1/instructions/{instruction_id}/audit")
def instruction_audit(instruction_id: str) -> Dict[str, Any]:
    _instruction_or_404(instruction_id)
    return {
        "instructionId": instruction_id,
        "events": _instructions.audit_trail(instruction_id),
    }


def _mutate_instruction(
    instruction_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    inst = _instruction_or_404(instruction_id)
    version = inst.version
    try:
        evt = getattr(inst, command)(correlation_id=cid, **kwargs)
        _instructions.append(instruction_id, [evt], version)
    except (CustodyError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return inst.snapshot()
