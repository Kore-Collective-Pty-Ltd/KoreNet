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
        return {"correlationId": cid, "asset": asset.snapshot()}
    except (ChainError, TokenError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/assets/{asset_id}/transfer")
def transfer(asset_id: str, req: TransferReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    asset = _asset_or_404(asset_id)
    try:
        amt = TokenAmount.from_display(req.display_amount, asset.decimals, asset.symbol)
        v = asset.version
        evt = asset.transfer(from_holder=req.from_holder, to_holder=req.to_holder,
                             amount=amt, correlation_id=cid)
        _assets.append(asset.aggregate_id, [evt], v)
        return {"correlationId": cid, "asset": asset.snapshot()}
    except (ChainError, TokenError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/assets/{asset_id}/burn")
def burn(asset_id: str, req: AmountReq, x_correlation_id: Optional[str] = Header(None)):
    cid = _cid(x_correlation_id)
    asset = _asset_or_404(asset_id)
    try:
        amt = TokenAmount.from_display(req.display_amount, asset.decimals, asset.symbol)
        v = asset.version
        evt = asset.burn(from_holder=req.holder, amount=amt, correlation_id=cid)
        _assets.append(asset.aggregate_id, [evt], v)
        return {"correlationId": cid, "asset": asset.snapshot()}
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
        return {
            "correlationId": cid, "swap": swap.snapshot(), "executionMode": "propose-only",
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
