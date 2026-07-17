"""KorePricing domain — event-sourced instrument valuation, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``Instrument`` — priceable reference data plus lifecycle. Bonds carry face,
    coupon and term so a theoretical price can be derived from a YTM using the
    real pricing engine. Lifecycle LISTED <-> SUSPENDED, terminal MATURED /
    DELISTED. Pricing is read-only and never changes state.

  * ``PriceBook`` — a single-currency book of published marks (unit prices) per
    instrument. ``publish_mark`` appends an as-of mark; ``latest_mark`` reads the
    most recent. Marks are observations, not value movement.

  * ``ValuationRun`` — a mark-to-market run over a set of positions. Lifecycle
    DRAFT -> VALUED -> REVALUATION_PROPOSED (gated) -> CLOSED. ``value`` computes
    per-position market value and unrealised P&L from supplied marks (read-only
    compute). ``propose_revaluation`` NEVER books P&L — it stops at
    REVALUATION_PROPOSED and emits a gated runbook.

Money is exact ``Money``; valuation math is exact-decimal. Invalid transitions
RAISE (``PricingError``). Nothing moves value; every booking is proposed and gated.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from money import Money
from pricing import PricingError, mark_to_market, price_bond, unrealized_pnl

__all__ = [
    "PricingDomainError",
    "InstrumentState",
    "BookState",
    "RunState",
    "AssetClass",
    "DomainEvent",
    "InstrumentListed",
    "InstrumentSuspended",
    "InstrumentRelisted",
    "InstrumentMatured",
    "InstrumentDelisted",
    "BookOpened",
    "MarkPublished",
    "RunCreated",
    "PositionAdded",
    "RunValued",
    "RevaluationProposed",
    "RunClosed",
    "Instrument",
    "PriceBook",
    "ValuationRun",
]

SOURCE = "korepricing"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PricingDomainError(Exception):
    """Raised on any invalid pricing-domain transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class AssetClass(str, enum.Enum):
    BOND = "bond"
    EQUITY = "equity"


class InstrumentState(str, enum.Enum):
    LISTED = "listed"
    SUSPENDED = "suspended"
    MATURED = "matured"
    DELISTED = "delisted"


class BookState(str, enum.Enum):
    ACTIVE = "active"


class RunState(str, enum.Enum):
    DRAFT = "draft"
    VALUED = "valued"
    REVALUATION_PROPOSED = "revaluation_proposed"  # gated
    CLOSED = "closed"


# --------------------------------------------------------------------------- events


@dataclass(frozen=True)
class DomainEvent:
    aggregate_id: str
    correlation_id: str
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def event_type(self) -> str:
        name = type(self).__name__
        snake = "".join(("_" + c.lower()) if c.isupper() else c for c in name).lstrip(
            "_"
        )
        return f"korenet.pricing.{snake}.v1"

    def envelope(self) -> Dict[str, Any]:
        payload = {
            k: v
            for k, v in self.__dict__.items()
            if k not in {"aggregate_id", "correlation_id", "event_id", "occurred_at"}
        }
        return {
            "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
            "eventId": self.event_id,
            "eventType": self.event_type,
            "aggregateId": self.aggregate_id,
            "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at.isoformat(),
            "source": SOURCE,
            "payload": _jsonable(payload),
        }


# -- Instrument events


@dataclass(frozen=True)
class InstrumentListed(DomainEvent):
    symbol: str = ""
    asset_class: str = "bond"
    currency: str = ""
    face: Dict[str, Any] = field(default_factory=dict)
    coupon_rate: str = "0"
    periods: int = 0
    freq: int = 1


@dataclass(frozen=True)
class InstrumentSuspended(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class InstrumentRelisted(DomainEvent):
    pass


@dataclass(frozen=True)
class InstrumentMatured(DomainEvent):
    pass


@dataclass(frozen=True)
class InstrumentDelisted(DomainEvent):
    reason: str = ""


# -- PriceBook events


@dataclass(frozen=True)
class BookOpened(DomainEvent):
    name: str = ""
    currency: str = ""


@dataclass(frozen=True)
class MarkPublished(DomainEvent):
    instrument_id: str = ""
    unit_price: Dict[str, Any] = field(default_factory=dict)
    as_of: str = ""


# -- ValuationRun events


@dataclass(frozen=True)
class RunCreated(DomainEvent):
    name: str = ""
    currency: str = ""


@dataclass(frozen=True)
class PositionAdded(DomainEvent):
    instrument_id: str = ""
    quantity: str = "0"
    unit_cost: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RunValued(DomainEvent):
    results: List[Dict[str, Any]] = field(default_factory=list)
    net_cost: Dict[str, Any] = field(default_factory=dict)
    net_market: Dict[str, Any] = field(default_factory=dict)
    net_pnl: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RevaluationProposed(DomainEvent):
    runbook_id: str = ""
    net_pnl: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RunClosed(DomainEvent):
    pass


# --------------------------------------------------------------------------- Instrument


@dataclass
class Instrument:
    aggregate_id: str
    state: InstrumentState = InstrumentState.LISTED
    symbol: str = ""
    asset_class: AssetClass = AssetClass.BOND
    currency: str = ""
    face: Optional[Money] = None
    coupon_rate: str = "0"
    periods: int = 0
    freq: int = 1
    version: int = 0

    @classmethod
    def list_instrument(
        cls,
        *,
        symbol: str,
        asset_class: str,
        currency: str,
        face: Optional[Money] = None,
        coupon_rate: str = "0",
        periods: int = 0,
        freq: int = 1,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[Instrument, InstrumentListed]":
        if not symbol:
            raise PricingDomainError("symbol is required")
        try:
            ac = AssetClass(asset_class)
        except ValueError as exc:
            raise PricingDomainError(f"unknown asset_class: {asset_class}") from exc
        if ac == AssetClass.BOND:
            if face is None or not face.is_positive:
                raise PricingDomainError("a bond requires a positive face value")
            if periods <= 0 or freq <= 0:
                raise PricingDomainError("a bond requires periods > 0 and freq > 0")
            if face.currency != currency.upper():
                raise PricingDomainError("face currency must match instrument currency")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = InstrumentListed(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            symbol=symbol,
            asset_class=ac.value,
            currency=currency.upper(),
            face=face.to_dict() if face else {},
            coupon_rate=str(coupon_rate),
            periods=periods,
            freq=freq,
        )
        inst = cls(aggregate_id=agg_id)
        inst.apply(evt)
        return inst, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Instrument":
        inst = cls(aggregate_id=aggregate_id)
        for e in events:
            inst.apply(e)
        return inst

    def suspend(self, *, reason: str, correlation_id: str) -> InstrumentSuspended:
        if self.state != InstrumentState.LISTED:
            raise PricingDomainError("only a LISTED instrument can be suspended")
        evt = InstrumentSuspended(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def relist(self, *, correlation_id: str) -> InstrumentRelisted:
        if self.state != InstrumentState.SUSPENDED:
            raise PricingDomainError("only a SUSPENDED instrument can be relisted")
        evt = InstrumentRelisted(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def mature(self, *, correlation_id: str) -> InstrumentMatured:
        if self.state in (InstrumentState.MATURED, InstrumentState.DELISTED):
            raise PricingDomainError("instrument is already terminal")
        if self.asset_class != AssetClass.BOND:
            raise PricingDomainError("only a bond can mature")
        evt = InstrumentMatured(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def delist(self, *, reason: str = "", correlation_id: str) -> InstrumentDelisted:
        if self.state == InstrumentState.DELISTED:
            raise PricingDomainError("instrument is already delisted")
        evt = InstrumentDelisted(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def theoretical_price(self, ytm: str) -> Decimal:
        """Read-only theoretical clean price per 100 face (bonds only)."""
        if self.asset_class != AssetClass.BOND:
            raise PricingDomainError("theoretical_price is only defined for bonds")
        if self.state in (InstrumentState.MATURED, InstrumentState.DELISTED):
            raise PricingDomainError("cannot price a terminal instrument")
        try:
            return price_bond(
                self.face.amount,  # type: ignore[union-attr]
                self.coupon_rate,
                ytm,
                self.periods,
                self.freq,
            )
        except PricingError as exc:
            raise PricingDomainError(str(exc)) from exc

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise PricingDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_InstrumentListed(self, e: InstrumentListed) -> None:
        self.state = InstrumentState.LISTED
        self.symbol = e.symbol
        self.asset_class = AssetClass(e.asset_class)
        self.currency = e.currency
        self.face = Money.from_dict(e.face) if e.face else None
        self.coupon_rate = e.coupon_rate
        self.periods = e.periods
        self.freq = e.freq

    def _apply_InstrumentSuspended(self, e: InstrumentSuspended) -> None:
        self.state = InstrumentState.SUSPENDED

    def _apply_InstrumentRelisted(self, e: InstrumentRelisted) -> None:
        self.state = InstrumentState.LISTED

    def _apply_InstrumentMatured(self, e: InstrumentMatured) -> None:
        self.state = InstrumentState.MATURED

    def _apply_InstrumentDelisted(self, e: InstrumentDelisted) -> None:
        self.state = InstrumentState.DELISTED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "instrumentId": self.aggregate_id,
            "state": self.state.value,
            "symbol": self.symbol,
            "assetClass": self.asset_class.value,
            "currency": self.currency,
            "face": self.face.to_dict() if self.face else None,
            "couponRate": self.coupon_rate,
            "periods": self.periods,
            "freq": self.freq,
            "version": self.version,
        }


# --------------------------------------------------------------------------- PriceBook


@dataclass
class PriceBook:
    aggregate_id: str
    state: BookState = BookState.ACTIVE
    name: str = ""
    currency: str = ""
    marks: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        name: str,
        currency: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[PriceBook, BookOpened]":
        if not name:
            raise PricingDomainError("book name is required")
        try:
            Money.zero(currency)
        except Exception as exc:
            raise PricingDomainError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = BookOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            name=name,
            currency=currency.upper(),
        )
        b = cls(aggregate_id=agg_id)
        b.apply(evt)
        return b, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "PriceBook":
        b = cls(aggregate_id=aggregate_id)
        for e in events:
            b.apply(e)
        return b

    def publish_mark(
        self, *, instrument_id: str, unit_price: Money, as_of: str, correlation_id: str
    ) -> MarkPublished:
        if not instrument_id:
            raise PricingDomainError("instrument_id is required")
        if not isinstance(unit_price, Money):
            raise PricingDomainError("unit_price must be Money")
        if unit_price.currency != self.currency:
            raise PricingDomainError("mark currency must match book currency")
        if unit_price.is_negative:
            raise PricingDomainError("mark cannot be negative")
        if not as_of:
            raise PricingDomainError("as_of is required")
        evt = MarkPublished(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            instrument_id=instrument_id,
            unit_price=unit_price.to_dict(),
            as_of=as_of,
        )
        self.apply(evt)
        return evt

    def latest_mark(self, instrument_id: str) -> Optional[Money]:
        rec = self.marks.get(instrument_id)
        if rec is None:
            return None
        return Money.from_dict(rec["unit_price"])

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise PricingDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_BookOpened(self, e: BookOpened) -> None:
        self.state = BookState.ACTIVE
        self.name = e.name
        self.currency = e.currency

    def _apply_MarkPublished(self, e: MarkPublished) -> None:
        self.marks[e.instrument_id] = {"unit_price": e.unit_price, "as_of": e.as_of}

    def snapshot(self) -> Dict[str, Any]:
        return {
            "bookId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "currency": self.currency,
            "markCount": len(self.marks),
            "marks": {
                k: {"unitPrice": v["unit_price"], "asOf": v["as_of"]}
                for k, v in self.marks.items()
            },
            "version": self.version,
        }


# --------------------------------------------------------------------------- ValuationRun


@dataclass
class ValuationRun:
    aggregate_id: str
    state: RunState = RunState.DRAFT
    name: str = ""
    currency: str = ""
    positions: List[Dict[str, Any]] = field(default_factory=list)
    results: List[Dict[str, Any]] = field(default_factory=list)
    net_cost: Optional[Money] = None
    net_market: Optional[Money] = None
    net_pnl: Optional[Money] = None
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        name: str,
        currency: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[ValuationRun, RunCreated]":
        if not name:
            raise PricingDomainError("run name is required")
        try:
            Money.zero(currency)
        except Exception as exc:
            raise PricingDomainError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = RunCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            name=name,
            currency=currency.upper(),
        )
        r = cls(aggregate_id=agg_id)
        r.apply(evt)
        return r, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "ValuationRun":
        r = cls(aggregate_id=aggregate_id)
        for e in events:
            r.apply(e)
        return r

    def add_position(
        self,
        *,
        instrument_id: str,
        quantity: str,
        unit_cost: Money,
        correlation_id: str,
    ) -> PositionAdded:
        if self.state != RunState.DRAFT:
            raise PricingDomainError("positions can only be added to a DRAFT run")
        if not instrument_id:
            raise PricingDomainError("instrument_id is required")
        if any(p["instrument_id"] == instrument_id for p in self.positions):
            raise PricingDomainError("position already in run")
        if not isinstance(unit_cost, Money) or unit_cost.currency != self.currency:
            raise PricingDomainError("unit_cost currency must match run currency")
        try:
            qty = Decimal(str(quantity))
        except Exception as exc:
            raise PricingDomainError(f"invalid quantity: {quantity!r}") from exc
        if qty <= 0:
            raise PricingDomainError("quantity must be positive")
        evt = PositionAdded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            instrument_id=instrument_id,
            quantity=str(quantity),
            unit_cost=unit_cost.to_dict(),
        )
        self.apply(evt)
        return evt

    def value(self, marks: Mapping[str, Money], *, correlation_id: str) -> RunValued:
        """Compute market value and unrealised P&L for every position (read-only)."""
        if self.state != RunState.DRAFT:
            raise PricingDomainError("only a DRAFT run can be valued")
        if not self.positions:
            raise PricingDomainError("cannot value a run with no positions")
        results: List[Dict[str, Any]] = []
        net_cost = Money.zero(self.currency)
        net_market = Money.zero(self.currency)
        for pos in self.positions:
            iid = pos["instrument_id"]
            mark = marks.get(iid)
            if mark is None:
                raise PricingDomainError(f"missing mark for instrument {iid}")
            if not isinstance(mark, Money) or mark.currency != self.currency:
                raise PricingDomainError(
                    f"mark for {iid} must be Money in {self.currency}"
                )
            qty = Decimal(pos["quantity"])
            unit_cost = Money.from_dict(pos["unit_cost"])
            try:
                cost = mark_to_market(qty, unit_cost)
                market = mark_to_market(qty, mark)
                pnl = unrealized_pnl(cost, market)
            except PricingError as exc:
                raise PricingDomainError(str(exc)) from exc
            net_cost = net_cost.add(cost)
            net_market = net_market.add(market)
            results.append(
                {
                    "instrument_id": iid,
                    "quantity": pos["quantity"],
                    "cost": cost.to_dict(),
                    "market": market.to_dict(),
                    "pnl": pnl.to_dict(),
                }
            )
        net_pnl = net_market.subtract(net_cost)
        evt = RunValued(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            results=results,
            net_cost=net_cost.to_dict(),
            net_market=net_market.to_dict(),
            net_pnl=net_pnl.to_dict(),
        )
        self.apply(evt)
        return evt

    def propose_revaluation(
        self, *, runbook_id: str, correlation_id: str
    ) -> RevaluationProposed:
        """Valued run -> PROPOSE a P&L revaluation booking. Never books here."""
        if self.state != RunState.VALUED:
            raise PricingDomainError(
                "revaluation can only be proposed for a VALUED run"
            )
        evt = RevaluationProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            net_pnl=self.net_pnl.to_dict(),  # type: ignore[union-attr]
        )
        self.apply(evt)
        return evt

    def close(self, *, correlation_id: str) -> RunClosed:
        if self.state not in (RunState.VALUED, RunState.REVALUATION_PROPOSED):
            raise PricingDomainError("only a VALUED or proposed run can be closed")
        evt = RunClosed(aggregate_id=self.aggregate_id, correlation_id=correlation_id)
        self.apply(evt)
        return evt

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise PricingDomainError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_RunCreated(self, e: RunCreated) -> None:
        self.state = RunState.DRAFT
        self.name = e.name
        self.currency = e.currency

    def _apply_PositionAdded(self, e: PositionAdded) -> None:
        self.positions.append(
            {
                "instrument_id": e.instrument_id,
                "quantity": e.quantity,
                "unit_cost": e.unit_cost,
            }
        )

    def _apply_RunValued(self, e: RunValued) -> None:
        self.state = RunState.VALUED
        self.results = list(e.results)
        self.net_cost = Money.from_dict(e.net_cost)
        self.net_market = Money.from_dict(e.net_market)
        self.net_pnl = Money.from_dict(e.net_pnl)

    def _apply_RevaluationProposed(self, e: RevaluationProposed) -> None:
        self.state = RunState.REVALUATION_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_RunClosed(self, e: RunClosed) -> None:
        self.state = RunState.CLOSED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "runId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "currency": self.currency,
            "positionCount": len(self.positions),
            "positions": [
                {
                    "instrumentId": p["instrument_id"],
                    "quantity": p["quantity"],
                    "unitCost": p["unit_cost"],
                }
                for p in self.positions
            ],
            "results": [
                {
                    "instrumentId": r["instrument_id"],
                    "quantity": r["quantity"],
                    "cost": r["cost"],
                    "market": r["market"],
                    "pnl": r["pnl"],
                }
                for r in self.results
            ],
            "netCost": self.net_cost.to_dict() if self.net_cost else None,
            "netMarket": self.net_market.to_dict() if self.net_market else None,
            "netPnl": self.net_pnl.to_dict() if self.net_pnl else None,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- helpers


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, enum.Enum):
        return obj.value
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, Mapping):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj
