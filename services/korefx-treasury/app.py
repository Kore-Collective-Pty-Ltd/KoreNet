"""KoreFX Treasury — HTTP surface (FastAPI).

Exposes three bounded contexts, all propose-only:

  FX deals ......... quote / book / confirm / PROPOSE settlement (gated) /
      cancel  + audit. Counter amount and value date are computed by the real
      rate engine.
  Trading books .... open / set limit / apply confirmed deal (over-limit guard) /
      PROPOSE rebalance (gated) / suspend / reactivate + audit.
  Rate cards ....... create / add quote / publish / supersede / rate lookup
      (with cross-rate derivation) + audit.

DOCTRINE — nothing executes value movement. A confirmed FX deal reaches
SETTLEMENT_PROPOSED and STOPS; the actual settlement is a gated runbook-executor
action (CONFIRM RUNBOOK EXECUTION + PNR preflight). Money and rates are exact
Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from datetime import date
from typing import Any, Dict, List, Optional

sys.path.insert(0, os.path.dirname(__file__))

# Canonical payment-truth controls (services/shared), optional import: the
# propose-settlement/propose-rebalance transitions are internal outcomes
# that advance workflow — each is preceded by a durable
# InternalOutcomeDecision. These services NEVER hold settlement evidence:
# payment-adjacent responses carry canonicalEvidenceClass=None.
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

from domain import FxDeal, FxError, RateCard, TradingBook  # noqa: E402
from fxrate import CurrencyPair, FxRateError, derive_rate  # noqa: E402
from money import Money, MoneyError  # noqa: E402
from store import (
    ConcurrencyError,
    EventPublisher,
    EventStore,
    Repository,
    emit_error,
)  # noqa: E402

VERSION = "1.0.0"
SERVICE = "korefx-treasury"
DEAL_SETTLE_RUNBOOK = "RB-FX-DEAL-SETTLE-001"
BOOK_REBALANCE_RUNBOOK = "RB-FX-BOOK-REBALANCE-001"

app = FastAPI(title="KoreFX Treasury", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_deals = Repository(_store, _publisher, FxDeal.rehydrate)
_books = Repository(_store, _publisher, TradingBook.rehydrate)
_cards = Repository(_store, _publisher, RateCard.rehydrate)

# Durable internal-outcome decisions (KOREFX_TREASURY_DECISION_LOG_PATH;
# in-memory only when unset/unavailable). Internal opinions — never
# settlement evidence.
_DECISIONS = (
    _tw.DecisionRecorder(
        SERVICE,
        log_path=os.environ.get("KOREFX_TREASURY_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:korefx-treasury",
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
        "runbooks": [DEAL_SETTLE_RUNBOOK, BOOK_REBALANCE_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class QuoteDealReq(BaseModel):
    pair: str
    side: str
    notional: MoneyReq
    rate: str
    trade_date: str
    tenor: str = "SPOT"
    counterparty: str = ""
    book_id: str = ""


class ConfirmReq(BaseModel):
    external_reference: str = ""


class CancelReq(BaseModel):
    reason: str = ""


class OpenBookReq(BaseModel):
    name: str
    base_currency: str


class LimitReq(BaseModel):
    currency: str
    limit: str


class ApplyDealReq(BaseModel):
    deal_id: str


class SuspendReq(BaseModel):
    reason: str = ""


class CreateCardReq(BaseModel):
    name: str
    base_currency: str


class QuoteReq(BaseModel):
    pair: str
    rate: str


class SupersedeReq(BaseModel):
    reason: str = ""


# ================================================================= FX deals


def _deal_or_404(deal_id: str) -> FxDeal:
    deal = _deals.load(deal_id)
    if deal is None:
        raise HTTPException(status_code=404, detail="deal not found")
    return deal


@app.post("/api/v1/deals")
def quote_deal(
    req: QuoteDealReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    notional = _money(req.notional.amount, req.notional.currency)
    trade_date = _parse_date(req.trade_date, "trade_date")
    try:
        deal, evt = FxDeal.quote(
            pair=req.pair,
            side=req.side,
            notional=notional,
            rate=req.rate,
            trade_date=trade_date,
            tenor=req.tenor,
            counterparty=req.counterparty,
            book_id=req.book_id,
            correlation_id=cid,
        )
    except FxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _deals.save_new(deal.aggregate_id, [evt])
    return deal.snapshot()


@app.post("/api/v1/deals/{deal_id}/book")
def book_deal(
    deal_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_deal(deal_id, "book", _cid(x_correlation_id))


@app.post("/api/v1/deals/{deal_id}/confirm")
def confirm_deal(
    deal_id: str, req: ConfirmReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_deal(
        deal_id,
        "confirm",
        _cid(x_correlation_id),
        external_reference=req.external_reference,
    )


@app.post("/api/v1/deals/{deal_id}/propose-settlement")
def propose_settlement(
    deal_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    snap = _mutate_deal(
        deal_id, "propose_settlement", cid, runbook_id=DEAL_SETTLE_RUNBOOK
    )
    _record_decision(
        scope=f"korefx-treasury:deal:{deal_id}",
        decision="accept_for_purpose",
        rule_id="fx.propose-settlement",
        evidence_ref=DEAL_SETTLE_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before settlement",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        DEAL_SETTLE_RUNBOOK,
        "FX settlement is not executed here — confirm the runbook to settle.",
    )
    return snap


@app.post("/api/v1/deals/{deal_id}/cancel")
def cancel_deal(
    deal_id: str, req: CancelReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_deal(deal_id, "cancel", _cid(x_correlation_id), reason=req.reason)


@app.get("/api/v1/deals/{deal_id}")
def get_deal(deal_id: str) -> Dict[str, Any]:
    return _deal_or_404(deal_id).snapshot()


@app.get("/api/v1/deals/{deal_id}/audit")
def deal_audit(deal_id: str) -> Dict[str, Any]:
    _deal_or_404(deal_id)
    return {"dealId": deal_id, "events": _deals.audit_trail(deal_id)}


def _mutate_deal(deal_id: str, command: str, cid: str, **kwargs: Any) -> Dict[str, Any]:
    deal = _deal_or_404(deal_id)
    version = deal.version
    try:
        evt = getattr(deal, command)(correlation_id=cid, **kwargs)
        _deals.append(deal_id, [evt], version)
    except FxError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ConcurrencyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return deal.snapshot()


# ================================================================= trading books


def _book_or_404(book_id: str) -> TradingBook:
    book = _books.load(book_id)
    if book is None:
        raise HTTPException(status_code=404, detail="book not found")
    return book


@app.post("/api/v1/books")
def open_book(
    req: OpenBookReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        book, evt = TradingBook.open(
            name=req.name, base_currency=req.base_currency, correlation_id=cid
        )
    except FxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _books.save_new(book.aggregate_id, [evt])
    return book.snapshot()


@app.post("/api/v1/books/{book_id}/limit")
def set_limit(
    book_id: str, req: LimitReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_book(
        book_id,
        "set_limit",
        _cid(x_correlation_id),
        currency=req.currency,
        limit=req.limit,
    )


@app.post("/api/v1/books/{book_id}/apply-deal")
def apply_deal(
    book_id: str, req: ApplyDealReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    book = _book_or_404(book_id)
    deal = _deal_or_404(req.deal_id)
    version = book.version
    try:
        evt = book.apply_deal(deal=deal, correlation_id=cid)
        _books.append(book_id, [evt], version)
    except FxError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return book.snapshot()


@app.post("/api/v1/books/{book_id}/propose-rebalance")
def propose_rebalance(
    book_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    snap = _mutate_book(
        book_id, "propose_rebalance", cid, runbook_id=BOOK_REBALANCE_RUNBOOK
    )
    _record_decision(
        scope=f"korefx-treasury:book:{book_id}",
        decision="accept_for_purpose",
        rule_id="fx.propose-rebalance",
        evidence_ref=BOOK_REBALANCE_RUNBOOK,
        next_action="gated runbook-executor confirms runbook before flatten",
    )
    snap["canonicalEvidenceClass"] = None
    snap["truthNote"] = (
        "internal proposal only — no settlement evidence class is asserted"
    )
    snap["gatedExecution"] = _gate(
        BOOK_REBALANCE_RUNBOOK,
        "Rebalancing is not executed here — confirm the runbook to flatten.",
    )
    return snap


@app.post("/api/v1/books/{book_id}/suspend")
def suspend_book(
    book_id: str, req: SuspendReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_book(book_id, "suspend", _cid(x_correlation_id), reason=req.reason)


@app.post("/api/v1/books/{book_id}/reactivate")
def reactivate_book(
    book_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_book(book_id, "reactivate", _cid(x_correlation_id))


@app.get("/api/v1/books/{book_id}")
def get_book(book_id: str) -> Dict[str, Any]:
    return _book_or_404(book_id).snapshot()


@app.get("/api/v1/books/{book_id}/audit")
def book_audit(book_id: str) -> Dict[str, Any]:
    _book_or_404(book_id)
    return {"bookId": book_id, "events": _books.audit_trail(book_id)}


def _mutate_book(book_id: str, command: str, cid: str, **kwargs: Any) -> Dict[str, Any]:
    book = _book_or_404(book_id)
    version = book.version
    try:
        evt = getattr(book, command)(correlation_id=cid, **kwargs)
        _books.append(book_id, [evt], version)
    except FxError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ConcurrencyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return book.snapshot()


# ================================================================= rate cards


def _card_or_404(card_id: str) -> RateCard:
    card = _cards.load(card_id)
    if card is None:
        raise HTTPException(status_code=404, detail="rate card not found")
    return card


@app.post("/api/v1/rate-cards")
def create_card(
    req: CreateCardReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        card, evt = RateCard.create(
            name=req.name, base_currency=req.base_currency, correlation_id=cid
        )
    except FxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _cards.save_new(card.aggregate_id, [evt])
    return card.snapshot()


@app.post("/api/v1/rate-cards/{card_id}/quotes")
def add_quote(
    card_id: str, req: QuoteReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_card(
        card_id, "add_quote", _cid(x_correlation_id), pair=req.pair, rate=req.rate
    )


@app.post("/api/v1/rate-cards/{card_id}/publish")
def publish_card(
    card_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_card(card_id, "publish", _cid(x_correlation_id))


@app.post("/api/v1/rate-cards/{card_id}/supersede")
def supersede_card(
    card_id: str, req: SupersedeReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_card(card_id, "supersede", _cid(x_correlation_id), reason=req.reason)


@app.get("/api/v1/rate-cards/{card_id}")
def get_card(card_id: str) -> Dict[str, Any]:
    return _card_or_404(card_id).snapshot()


@app.get("/api/v1/rate-cards/{card_id}/rate/{pair}")
def card_rate(card_id: str, pair: str) -> Dict[str, Any]:
    card = _card_or_404(card_id)
    try:
        rate = card.rate_for(pair)
    except FxError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    cp = CurrencyPair.parse(pair)
    return {
        "cardId": card_id,
        "pair": cp.code,
        "rate": str(rate),
        "derived": cp.code not in card.quotes,
    }


@app.get("/api/v1/rate-cards/{card_id}/audit")
def card_audit(card_id: str) -> Dict[str, Any]:
    _card_or_404(card_id)
    return {"cardId": card_id, "events": _cards.audit_trail(card_id)}


def _mutate_card(card_id: str, command: str, cid: str, **kwargs: Any) -> Dict[str, Any]:
    card = _card_or_404(card_id)
    version = card.version
    try:
        evt = getattr(card, command)(correlation_id=cid, **kwargs)
        _cards.append(card_id, [evt], version)
    except FxError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except ConcurrencyError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return card.snapshot()
