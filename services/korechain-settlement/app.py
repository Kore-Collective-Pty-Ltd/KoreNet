"""KoreChain settlement & tokenization — HTTP surface (FastAPI).

Exposes:
  Tokenization ... tokenize asset, allowlist holder, mint, transfer (compliance-aware), burn
  Escrow swaps ... create atomic swap, fund leg, PROPOSE settlement (gated), cancel
  Registry ....... asset snapshot, balances, audit trail

DOCTRINE — no on-chain execution or real settlement occurs here. An escrow swap can
only reach SETTLEMENT_PROPOSED; the atomic exchange is a gated runbook action
(settlement guarantee enforced by the gated executor: both legs or neither).
Token amounts are exact integer base units — no float anywhere.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))
_SHARED = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "shared"))
if os.path.isdir(_SHARED):
    sys.path.insert(0, _SHARED)

# Canonical payment-truth controls (services/shared), optional import: mint /
# transfer / propose-settlement are internal outcomes on the tokenized ledger
# — each is preceded by a durable InternalOutcomeDecision. These are INTERNAL
# books only: token movements here are never rail settlement or
# beneficiary-credit evidence, so payment-adjacent responses carry
# canonicalEvidenceClass=None.
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - shared not shipped in image
    _tw = None

from fastapi import Body, FastAPI, Header, HTTPException, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from domain import ChainError, EscrowSwap, TokenizedAsset  # noqa: E402
from store import EventPublisher, EventStore, Repository, emit_error  # noqa: E402
from tokenamount import TokenAmount, TokenError  # noqa: E402

VERSION = "1.0.0"
SERVICE = "korechain-settlement"
SETTLEMENT_RUNBOOK = "RB-CHAIN-ATOMIC-SETTLE-001"

app = FastAPI(title="KoreChain Settlement & Tokenization", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_assets = Repository(_store, _publisher, TokenizedAsset.rehydrate)
_swaps = Repository(_store, _publisher, EscrowSwap.rehydrate)

# Durable internal-outcome decisions (KORECHAIN_SETTLEMENT_DECISION_LOG_PATH;
# in-memory only when unset/unavailable). Internal opinions — never
# settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KORECHAIN_SETTLEMENT_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:korechain-settlement",
    )
    if _tw is not None
    else None
)

# Durable idempotency guard for token balance mutations (transfer / burn):
# X-Idempotency-Key is required; a replayed key returns the stored response
# without re-executing, and the same key with a different payload fails
# closed (KORECHAIN_SETTLEMENT_IDEMPOTENCY_PATH; in-memory when unset).
_IDEM = (
    _tw.IdempotencyGuard(
        SERVICE,
        log_path=os.environ.get("KORECHAIN_SETTLEMENT_IDEMPOTENCY_PATH", "")
        .strip()
        or None,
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


@app.middleware("http")
async def correlation_mw(request: Request, call_next):
    cid = request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    try:
        response = await call_next(request)
    except Exception as exc:
        emit_error("infrastructure", "UNHANDLED", str(exc), correlation_id=cid, severity="CRITICAL")
        return JSONResponse(status_code=500, content={"error": "internal", "correlationId": cid})
    response.headers["X-Correlation-Id"] = cid
    return response


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> Dict[str, Any]:
    return {"status": "ready", "service": SERVICE, "executionMode": "propose-only",
            "settlementRunbook": SETTLEMENT_RUNBOOK}


# ------------------------------------------------------------------- models

class TokenizeReq(BaseModel):
    asset_id: str
    symbol: str
    decimals: int = 2
    asset_class: str = "treasury"
    issuer_kore_id: str
    metadata: Dict[str, Any] = {}


class AllowlistReq(BaseModel):
    holder: str
    allowed: bool = True


class AmountReq(BaseModel):
    holder: str
    display_amount: str


class TransferReq(BaseModel):
    from_holder: str
    to_holder: str
    display_amount: str


class SwapLegReq(BaseModel):
    asset: str
    symbol: str
    decimals: int
    display_amount: str
    from_holder: str


class SwapCreateReq(BaseModel):
    leg_a: SwapLegReq
    leg_b: SwapLegReq


# ------------------------------------------------------------------- tokenization

@app.post("/api/v1/assets")
def tokenize_asset(req: TokenizeReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    try:
        asset, evt = TokenizedAsset.tokenize(
            asset_id=req.asset_id, symbol=req.symbol, decimals=req.decimals,
            asset_class=req.asset_class, issuer_kore_id=req.issuer_kore_id,
            metadata=req.metadata, correlation_id=cid)
        _assets.save_new(asset.aggregate_id, [evt])
        return {"correlationId": cid, "asset": asset.snapshot()}
    except ChainError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/assets/{asset_id}/allowlist")
def allowlist(asset_id: str, req: AllowlistReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    asset = _asset_or_404(asset_id)
    v = asset.version
    evt = asset.allowlist_holder(holder=req.holder, allowed=req.allowed, correlation_id=cid)
    _assets.append(asset.aggregate_id, [evt], v)
    return {"correlationId": cid, "allowlist": asset.allowlist}


@app.post("/api/v1/assets/{asset_id}/mint")
def mint(asset_id: str, req: AmountReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    asset = _asset_or_404(asset_id)
    try:
        amt = TokenAmount.from_display(req.display_amount, asset.decimals, asset.symbol)
        v = asset.version
        evt = asset.mint(to_holder=req.holder, amount=amt, correlation_id=cid)
        _assets.append(asset.aggregate_id, [evt], v)
        _record_decision(
            scope=f"korechain-settlement:asset:{asset_id}",
            decision="accept_for_purpose",
            rule_id="chain.mint",
            evidence_ref=f"asset:{asset_id}",
            next_action="internal tokenized ledger only — settlement evidence flows via korerecon",
        )
        snap = asset.snapshot()
        snap["canonicalEvidenceClass"] = None
        snap["truthNote"] = (
            "minted holding is internal tokenized-ledger state — not rail "
            "settlement or beneficiary credit evidence"
        )
        return {"correlationId": cid, "asset": snap}
    except (ChainError, TokenError) as e:
        raise HTTPException(status_code=400, detail=str(e))


def _require_idem_key(x_idempotency_key: Optional[str]) -> str:
    key = (x_idempotency_key or "").strip()
    if not key:
        raise HTTPException(
            status_code=400,
            detail="X-Idempotency-Key header is required for token balance "
            "mutations (fail-closed)",
        )
    if _IDEM is None or not _IDEM.available:
        raise HTTPException(
            status_code=503, detail="idempotency controls unavailable"
        )
    return key


def _guarded_mutation(
    *,
    scope: str,
    idem_key: str,
    fingerprint_payload: Dict[str, Any],
    execute,
):
    """Run ``execute`` under the idempotency guard.

    ``execute`` performs the domain mutation + store append and returns the
    response body. A replayed (key, payload) returns the stored response
    with ``duplicate``/``replayed`` markers; a conflicting key fails closed.
    """
    fingerprint = _IDEM.fingerprint(fingerprint_payload)
    try:
        with _IDEM.exclusive():
            prior = _IDEM.lookup(scope, idem_key, fingerprint)
            if prior is not None:
                body = dict(prior)
                body["duplicate"] = True
                body["replayed"] = True
                return body
            body = execute()
            _IDEM.complete(scope, idem_key, fingerprint, body)
            return body
    except _tw.IdempotencyConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@app.post("/api/v1/assets/{asset_id}/transfer")
def transfer(asset_id: str, req: TransferReq,
             x_idempotency_key: Optional[str] = Header(None),
             x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    idem_key = _require_idem_key(x_idempotency_key)
    asset = _asset_or_404(asset_id)
    # Destination guard: BOTH parties must be allowlisted — an unlisted
    # destination is refused before any balance moves (fail-closed).
    for holder, role in ((req.from_holder, "source"), (req.to_holder, "destination")):
        if not asset.allowlist.get(holder, False):
            raise HTTPException(
                status_code=403,
                detail=f"{role} holder is not allowlisted (compliance): {holder}",
            )
    try:
        amt = TokenAmount.from_display(req.display_amount, asset.decimals, asset.symbol)

        def _execute() -> Dict[str, Any]:
            v = asset.version
            evt = asset.transfer(from_holder=req.from_holder, to_holder=req.to_holder,
                                 amount=amt, correlation_id=cid)
            _assets.append(asset.aggregate_id, [evt], v)
            _record_decision(
                scope=f"korechain-settlement:asset:{asset_id}",
                decision="accept_for_purpose",
                rule_id="chain.transfer",
                evidence_ref=f"asset:{asset_id}",
                next_action="internal tokenized ledger only — settlement evidence flows via korerecon",
            )
            snap = asset.snapshot()
            snap["canonicalEvidenceClass"] = None
            snap["truthNote"] = (
                "transferred holding is internal tokenized-ledger state — not rail "
                "settlement or beneficiary credit evidence"
            )
            return {"correlationId": cid, "asset": snap}

        return _guarded_mutation(
            scope=SERVICE,
            idem_key=idem_key,
            fingerprint_payload={
                "asset": asset_id,
                "op": "transfer",
                "from": req.from_holder,
                "to": req.to_holder,
                "amount": req.display_amount,
            },
            execute=_execute,
        )
    except (ChainError, TokenError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/assets/{asset_id}/burn")
def burn(asset_id: str, req: AmountReq,
         x_idempotency_key: Optional[str] = Header(None),
         x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    idem_key = _require_idem_key(x_idempotency_key)
    asset = _asset_or_404(asset_id)
    # Destination/source guard: the burned-from holder must be allowlisted.
    if not asset.allowlist.get(req.holder, False):
        raise HTTPException(
            status_code=403,
            detail=f"source holder is not allowlisted (compliance): {req.holder}",
        )
    try:
        amt = TokenAmount.from_display(req.display_amount, asset.decimals, asset.symbol)

        def _execute() -> Dict[str, Any]:
            v = asset.version
            evt = asset.burn(from_holder=req.holder, amount=amt, correlation_id=cid)
            _assets.append(asset.aggregate_id, [evt], v)
            _record_decision(
                scope=f"korechain-settlement:asset:{asset_id}",
                decision="accept_for_purpose",
                rule_id="chain.burn",
                evidence_ref=f"asset:{asset_id}",
                next_action="internal tokenized ledger only — settlement evidence flows via korerecon",
            )
            snap = asset.snapshot()
            snap["canonicalEvidenceClass"] = None
            snap["truthNote"] = (
                "burned holding is internal tokenized-ledger state — not rail "
                "settlement or beneficiary credit evidence"
            )
            return {"correlationId": cid, "asset": snap}

        return _guarded_mutation(
            scope=SERVICE,
            idem_key=idem_key,
            fingerprint_payload={
                "asset": asset_id,
                "op": "burn",
                "holder": req.holder,
                "amount": req.display_amount,
            },
            execute=_execute,
        )
    except (ChainError, TokenError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/v1/assets/{asset_id}")
def get_asset(asset_id: str):
    return _asset_or_404(asset_id).snapshot()


@app.get("/api/v1/assets/{asset_id}/balance/{holder}")
def balance(asset_id: str, holder: str):
    asset = _asset_or_404(asset_id)
    return {"holder": holder, "balance": asset.balance_of(holder).to_dict()}


# ------------------------------------------------------------------- escrow swaps

@app.post("/api/v1/swaps")
def create_swap(req: SwapCreateReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    try:
        a = TokenAmount.from_display(req.leg_a.display_amount, req.leg_a.decimals, req.leg_a.symbol)
        b = TokenAmount.from_display(req.leg_b.display_amount, req.leg_b.decimals, req.leg_b.symbol)
        swap, evt = EscrowSwap.create(
            leg_a_asset=req.leg_a.asset, leg_a_amount=a, leg_a_from=req.leg_a.from_holder,
            leg_b_asset=req.leg_b.asset, leg_b_amount=b, leg_b_from=req.leg_b.from_holder,
            correlation_id=cid)
        _swaps.save_new(swap.aggregate_id, [evt])
        return {"correlationId": cid, "swap": swap.snapshot()}
    except (ChainError, TokenError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/swaps/{swap_id}/fund")
def fund_leg(swap_id: str, leg: str = Body(..., embed=True),
             x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    swap = _swap_or_404(swap_id)
    try:
        v = swap.version
        evt = swap.fund_leg(leg=leg, correlation_id=cid)
        _swaps.append(swap.aggregate_id, [evt], v)
        return {"correlationId": cid, "swap": swap.snapshot()}
    except ChainError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/swaps/{swap_id}/propose-settlement")
def propose_settlement(swap_id: str, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    swap = _swap_or_404(swap_id)
    try:
        v = swap.version
        evt = swap.propose_settlement(runbook_id=SETTLEMENT_RUNBOOK, correlation_id=cid)
        _swaps.append(swap.aggregate_id, [evt], v)
        _record_decision(
            scope=f"korechain-settlement:swap:{swap_id}",
            decision="accept_for_purpose",
            rule_id="chain.propose-settlement",
            evidence_ref=SETTLEMENT_RUNBOOK,
            next_action="gated runbook-executor confirms runbook before atomic settlement",
        )
        return {
            "correlationId": cid, "swap": swap.snapshot(), "executionMode": "propose-only",
            "canonicalEvidenceClass": None,
            "truthNote": "internal proposal only — no settlement evidence class is asserted",
            "gatedExecution": {
                "runbookId": SETTLEMENT_RUNBOOK,
                "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {SETTLEMENT_RUNBOOK}",
                "note": "Atomic settlement (both legs or neither) is executed by the "
                        "gated runbook-executor with PNR preflight. This service only proposes.",
            },
        }
    except ChainError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.post("/api/v1/swaps/{swap_id}/cancel")
def cancel_swap(swap_id: str, reason: str = Body("", embed=True),
                x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    swap = _swap_or_404(swap_id)
    try:
        v = swap.version
        evt = swap.cancel(reason=reason, correlation_id=cid)
        _swaps.append(swap.aggregate_id, [evt], v)
        return {"correlationId": cid, "swap": swap.snapshot()}
    except ChainError as e:
        raise HTTPException(status_code=409, detail=str(e))


@app.get("/api/v1/swaps/{swap_id}")
def get_swap(swap_id: str):
    return _swap_or_404(swap_id).snapshot()


@app.get("/api/v1/swaps/{swap_id}/audit")
def swap_audit(swap_id: str):
    trail = _swaps.audit_trail(swap_id)
    if not trail:
        raise HTTPException(status_code=404, detail="swap not found")
    return {"swapId": swap_id, "events": trail}


# ------------------------------------------------------------------- helpers

def _asset_or_404(asset_id: str) -> TokenizedAsset:
    asset = _assets.load(asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="asset not found")
    return asset


def _swap_or_404(swap_id: str) -> EscrowSwap:
    swap = _swaps.load(swap_id)
    if swap is None:
        raise HTTPException(status_code=404, detail="swap not found")
    return swap
