"""KorePricing — HTTP surface (FastAPI).

Exposes three bounded contexts. Valuation is read-only compute; the only
value-moving action (booking a P&L revaluation) is propose-only and gated:

  Instruments . list / suspend / relist / mature / delist / theoretical price
      (read-only) / get + audit.
  Books ....... open / publish mark / get + audit.
  Runs ........ create / add position / value (read-only compute) / PROPOSE
      revaluation booking (gated) / close + audit.

DOCTRINE — nothing moves value. A valued run reaches REVALUATION_PROPOSED and
STOPS; booking the P&L is a gated runbook-executor action (CONFIRM RUNBOOK
EXECUTION + PNR preflight). All money is exact Decimal — no float.
"""

from __future__ import annotations

import os
import sys
import uuid
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

from domain import (  # noqa: E402
    Instrument,
    PriceBook,
    PricingDomainError,
    ValuationRun,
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
SERVICE = "korepricing"
REVALUE_RUNBOOK = "RB-PRICING-REVALUE-001"

app = FastAPI(title="KorePricing", version=VERSION)

_store = EventStore()
_publisher = EventPublisher()
_instruments = Repository(_store, _publisher, Instrument.rehydrate)
_books = Repository(_store, _publisher, PriceBook.rehydrate)
_runs = Repository(_store, _publisher, ValuationRun.rehydrate)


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
        "runbooks": [REVALUE_RUNBOOK],
    }


# ================================================================= models


class MoneyReq(BaseModel):
    amount: str
    currency: str


class ListInstrumentReq(BaseModel):
    symbol: str
    asset_class: str = "bond"
    currency: str
    face: Optional[MoneyReq] = None
    coupon_rate: str = "0"
    periods: int = 0
    freq: int = 1


class ReasonReq(BaseModel):
    reason: str = ""


class PriceReq(BaseModel):
    ytm: str


class OpenBookReq(BaseModel):
    name: str
    currency: str


class PublishMarkReq(BaseModel):
    instrument_id: str
    unit_price: MoneyReq
    as_of: str


class CreateRunReq(BaseModel):
    name: str
    currency: str


class AddPositionReq(BaseModel):
    instrument_id: str
    quantity: str
    unit_cost: MoneyReq


class ValueReq(BaseModel):
    marks: Dict[str, MoneyReq]


# ================================================================= instruments


def _instrument_or_404(iid: str) -> Instrument:
    i = _instruments.load(iid)
    if i is None:
        raise HTTPException(status_code=404, detail="instrument not found")
    return i


@app.post("/api/v1/instruments")
def list_instrument(
    req: ListInstrumentReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    face = _money(req.face.amount, req.face.currency) if req.face else None
    try:
        inst, evt = Instrument.list_instrument(
            symbol=req.symbol,
            asset_class=req.asset_class,
            currency=req.currency,
            face=face,
            coupon_rate=req.coupon_rate,
            periods=req.periods,
            freq=req.freq,
            correlation_id=cid,
        )
    except PricingDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _instruments.save_new(inst.aggregate_id, [evt])
    return inst.snapshot()


@app.post("/api/v1/instruments/{instrument_id}/suspend")
def suspend_instrument(
    instrument_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_instrument(
        instrument_id, "suspend", _cid(x_correlation_id), reason=req.reason
    )


@app.post("/api/v1/instruments/{instrument_id}/relist")
def relist_instrument(
    instrument_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_instrument(instrument_id, "relist", _cid(x_correlation_id))


@app.post("/api/v1/instruments/{instrument_id}/mature")
def mature_instrument(
    instrument_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_instrument(instrument_id, "mature", _cid(x_correlation_id))


@app.post("/api/v1/instruments/{instrument_id}/delist")
def delist_instrument(
    instrument_id: str, req: ReasonReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_instrument(
        instrument_id, "delist", _cid(x_correlation_id), reason=req.reason
    )


@app.post("/api/v1/instruments/{instrument_id}/price")
def price_instrument(instrument_id: str, req: PriceReq) -> Dict[str, Any]:
    inst = _instrument_or_404(instrument_id)
    try:
        price = inst.theoretical_price(req.ytm)
    except PricingDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {
        "instrumentId": instrument_id,
        "symbol": inst.symbol,
        "ytm": req.ytm,
        "cleanPricePer100": str(price),
    }


@app.get("/api/v1/instruments/{instrument_id}")
def get_instrument(instrument_id: str) -> Dict[str, Any]:
    return _instrument_or_404(instrument_id).snapshot()


@app.get("/api/v1/instruments/{instrument_id}/audit")
def instrument_audit(instrument_id: str) -> Dict[str, Any]:
    _instrument_or_404(instrument_id)
    return {
        "instrumentId": instrument_id,
        "events": _instruments.audit_trail(instrument_id),
    }


def _mutate_instrument(
    instrument_id: str, command: str, cid: str, **kwargs: Any
) -> Dict[str, Any]:
    inst = _instrument_or_404(instrument_id)
    version = inst.version
    try:
        evt = getattr(inst, command)(correlation_id=cid, **kwargs)
        _instruments.append(instrument_id, [evt], version)
    except (PricingDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return inst.snapshot()


# ================================================================= books


def _book_or_404(bid: str) -> PriceBook:
    b = _books.load(bid)
    if b is None:
        raise HTTPException(status_code=404, detail="book not found")
    return b


@app.post("/api/v1/books")
def open_book(
    req: OpenBookReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        b, evt = PriceBook.open(
            name=req.name, currency=req.currency, correlation_id=cid
        )
    except PricingDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _books.save_new(b.aggregate_id, [evt])
    return b.snapshot()


@app.post("/api/v1/books/{book_id}/marks")
def publish_mark(
    book_id: str, req: PublishMarkReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    unit_price = _money(req.unit_price.amount, req.unit_price.currency)
    return _mutate_book(
        book_id,
        "publish_mark",
        _cid(x_correlation_id),
        instrument_id=req.instrument_id,
        unit_price=unit_price,
        as_of=req.as_of,
    )


@app.get("/api/v1/books/{book_id}")
def get_book(book_id: str) -> Dict[str, Any]:
    return _book_or_404(book_id).snapshot()


@app.get("/api/v1/books/{book_id}/audit")
def book_audit(book_id: str) -> Dict[str, Any]:
    _book_or_404(book_id)
    return {"bookId": book_id, "events": _books.audit_trail(book_id)}


def _mutate_book(book_id: str, command: str, cid: str, **kwargs: Any) -> Dict[str, Any]:
    b = _book_or_404(book_id)
    version = b.version
    try:
        evt = getattr(b, command)(correlation_id=cid, **kwargs)
        _books.append(book_id, [evt], version)
    except (PricingDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return b.snapshot()


# ================================================================= valuation runs


def _run_or_404(rid: str) -> ValuationRun:
    r = _runs.load(rid)
    if r is None:
        raise HTTPException(status_code=404, detail="run not found")
    return r


@app.post("/api/v1/runs")
def create_run(
    req: CreateRunReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    cid = _cid(x_correlation_id)
    try:
        r, evt = ValuationRun.create(
            name=req.name, currency=req.currency, correlation_id=cid
        )
    except PricingDomainError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    _runs.save_new(r.aggregate_id, [evt])
    return r.snapshot()


@app.post("/api/v1/runs/{run_id}/positions")
def add_position(
    run_id: str, req: AddPositionReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    unit_cost = _money(req.unit_cost.amount, req.unit_cost.currency)
    return _mutate_run(
        run_id,
        "add_position",
        _cid(x_correlation_id),
        instrument_id=req.instrument_id,
        quantity=req.quantity,
        unit_cost=unit_cost,
    )


@app.post("/api/v1/runs/{run_id}/value")
def value_run(
    run_id: str, req: ValueReq, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    marks = {iid: _money(m.amount, m.currency) for iid, m in req.marks.items()}
    return _mutate_run(run_id, "value", _cid(x_correlation_id), marks=marks)


@app.post("/api/v1/runs/{run_id}/propose-revaluation")
def propose_revaluation(
    run_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    snap = _mutate_run(
        run_id,
        "propose_revaluation",
        _cid(x_correlation_id),
        runbook_id=REVALUE_RUNBOOK,
    )
    snap["gatedExecution"] = _gate(
        REVALUE_RUNBOOK,
        "Revaluation P&L is not booked here — confirm the runbook to post the adjustment.",
    )
    return snap


@app.post("/api/v1/runs/{run_id}/close")
def close_run(
    run_id: str, x_correlation_id: Optional[str] = Header(None)
) -> Dict[str, Any]:
    return _mutate_run(run_id, "close", _cid(x_correlation_id))


@app.get("/api/v1/runs/{run_id}")
def get_run(run_id: str) -> Dict[str, Any]:
    return _run_or_404(run_id).snapshot()


@app.get("/api/v1/runs/{run_id}/audit")
def run_audit(run_id: str) -> Dict[str, Any]:
    _run_or_404(run_id)
    return {"runId": run_id, "events": _runs.audit_trail(run_id)}


def _mutate_run(run_id: str, command: str, cid: str, **kwargs: Any) -> Dict[str, Any]:
    r = _run_or_404(run_id)
    version = r.version
    try:
        evt = getattr(r, command)(correlation_id=cid, **kwargs)
        _runs.append(run_id, [evt], version)
    except (PricingDomainError, ConcurrencyError) as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return r.snapshot()
