"""KoreFX treasury domain — event-sourced, propose-only.

Three aggregates, each the fold of an immutable event stream:

  * ``FxDeal`` — a single spot or forward FX deal. Lifecycle:
    QUOTED -> BOOKED -> CONFIRMED -> SETTLEMENT_PROPOSED (gated, terminal here),
    with CANCELLED reachable before confirmation. The counter amount is computed
    exactly from the notional and rate via ``fxrate.convert``; the value date is
    derived from the trade date and tenor. Settlement is NEVER executed here — a
    confirmed deal reaches SETTLEMENT_PROPOSED and STOPS; the actual value
    movement is a gated runbook action.

  * ``TradingBook`` — a currency book holding net positions per currency with
    per-currency exposure limits. Booking a deal shifts two positions (buy base:
    +base / −quote; sell base: −base / +quote). An over-limit booking RAISES
    (fail-closed) so the book never records a breach. Rebalancing is proposed,
    never executed.

  * ``RateCard`` — a published set of FX quotes. Lifecycle DRAFT -> PUBLISHED ->
    SUPERSEDED. Quotes are validated real rates; cross rates for pairs not
    directly quoted are derived with ``fxrate.derive_rate``.

Money is exact ``Money`` (Decimal); rates are exact ``Decimal``. Invalid
transitions RAISE (``FxError``). No float touches money or rates; nothing
executes value movement.
"""

from __future__ import annotations

import enum
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Mapping, Optional, Tuple

from fxrate import (
    CurrencyPair,
    FxRateError,
    convert,
    derive_rate,
    parse_rate,
    tenor_value_date,
)
from money import Money

__all__ = [
    "FxError",
    "DealSide",
    "DealType",
    "DealState",
    "BookState",
    "CardState",
    "DomainEvent",
    "FxDealQuoted",
    "FxDealBooked",
    "FxDealConfirmed",
    "FxDealSettlementProposed",
    "FxDealCancelled",
    "BookOpened",
    "BookLimitSet",
    "BookDealApplied",
    "BookRebalanceProposed",
    "BookSuspended",
    "BookReactivated",
    "RateCardCreated",
    "RateCardQuoteAdded",
    "RateCardPublished",
    "RateCardSuperseded",
    "FxDeal",
    "TradingBook",
    "RateCard",
]

SOURCE = "korefx-treasury"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FxError(Exception):
    """Raised on any invalid FX transition (fail-closed)."""


# --------------------------------------------------------------------------- enums


class DealSide(str, enum.Enum):
    BUY = "buy"  # buy base currency, sell quote currency
    SELL = "sell"  # sell base currency, buy quote currency


class DealType(str, enum.Enum):
    SPOT = "spot"
    FORWARD = "forward"


class DealState(str, enum.Enum):
    QUOTED = "quoted"
    BOOKED = "booked"
    CONFIRMED = "confirmed"
    SETTLEMENT_PROPOSED = "settlement_proposed"  # gated, terminal here
    CANCELLED = "cancelled"


class BookState(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"


class CardState(str, enum.Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    SUPERSEDED = "superseded"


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
        return f"korenet.fx.{snake}.v1"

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


# -- FxDeal events


@dataclass(frozen=True)
class FxDealQuoted(DomainEvent):
    pair: str = ""
    side: str = ""
    deal_type: str = ""
    tenor: str = ""
    notional: Dict[str, Any] = field(default_factory=dict)
    rate: str = "0"
    counter_amount: Dict[str, Any] = field(default_factory=dict)
    trade_date: str = ""
    value_date: str = ""
    counterparty: str = ""
    book_id: str = ""


@dataclass(frozen=True)
class FxDealBooked(DomainEvent):
    pass


@dataclass(frozen=True)
class FxDealConfirmed(DomainEvent):
    external_reference: str = ""


@dataclass(frozen=True)
class FxDealSettlementProposed(DomainEvent):
    runbook_id: str = ""
    notional: Dict[str, Any] = field(default_factory=dict)
    counter_amount: Dict[str, Any] = field(default_factory=dict)
    value_date: str = ""


@dataclass(frozen=True)
class FxDealCancelled(DomainEvent):
    reason: str = ""


# -- TradingBook events


@dataclass(frozen=True)
class BookOpened(DomainEvent):
    name: str = ""
    base_currency: str = ""


@dataclass(frozen=True)
class BookLimitSet(DomainEvent):
    currency: str = ""
    limit: str = "0"


@dataclass(frozen=True)
class BookDealApplied(DomainEvent):
    deal_id: str = ""
    pair: str = ""
    side: str = ""
    base_delta: str = "0"
    quote_delta: str = "0"
    base_currency: str = ""
    quote_currency: str = ""


@dataclass(frozen=True)
class BookRebalanceProposed(DomainEvent):
    runbook_id: str = ""
    positions: Dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class BookSuspended(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class BookReactivated(DomainEvent):
    pass


# -- RateCard events


@dataclass(frozen=True)
class RateCardCreated(DomainEvent):
    name: str = ""
    base_currency: str = ""


@dataclass(frozen=True)
class RateCardQuoteAdded(DomainEvent):
    pair: str = ""
    rate: str = "0"


@dataclass(frozen=True)
class RateCardPublished(DomainEvent):
    quote_count: int = 0


@dataclass(frozen=True)
class RateCardSuperseded(DomainEvent):
    reason: str = ""


# --------------------------------------------------------------------------- FxDeal


@dataclass
class FxDeal:
    aggregate_id: str
    state: DealState = DealState.QUOTED
    pair: str = ""
    side: DealSide = DealSide.BUY
    deal_type: DealType = DealType.SPOT
    tenor: str = "SPOT"
    notional: Optional[Money] = None
    rate: Optional[Decimal] = None
    counter_amount: Optional[Money] = None
    trade_date: Optional[date] = None
    value_date: Optional[date] = None
    counterparty: str = ""
    book_id: str = ""
    external_reference: str = ""
    runbook_id: str = ""
    version: int = 0

    @classmethod
    def quote(
        cls,
        *,
        pair: str,
        side: str,
        notional: Money,
        rate: "str | Decimal",
        trade_date: date,
        tenor: str = "SPOT",
        counterparty: str = "",
        book_id: str = "",
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[FxDeal, FxDealQuoted]":
        try:
            cp = CurrencyPair.parse(pair)
            dec_rate = parse_rate(rate)
        except FxRateError as exc:
            raise FxError(str(exc)) from exc
        if not isinstance(notional, Money) or not notional.is_positive:
            raise FxError("notional must be a positive Money")
        if notional.currency != cp.base:
            raise FxError(
                f"notional currency {notional.currency} must equal pair base {cp.base}"
            )
        try:
            side_enum = DealSide(side)
        except ValueError as exc:
            raise FxError(f"invalid side {side!r} (buy|sell)") from exc
        key = (tenor or "SPOT").strip().upper()
        deal_type = DealType.SPOT if key == "SPOT" else DealType.FORWARD
        try:
            value_date = tenor_value_date(trade_date, key)
            counter = convert(notional, dec_rate, cp.quote)
        except FxRateError as exc:
            raise FxError(str(exc)) from exc
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = FxDealQuoted(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            pair=cp.code,
            side=side_enum.value,
            deal_type=deal_type.value,
            tenor=key,
            notional=notional.to_dict(),
            rate=str(dec_rate),
            counter_amount=counter.to_dict(),
            trade_date=trade_date.isoformat(),
            value_date=value_date.isoformat(),
            counterparty=counterparty,
            book_id=book_id,
        )
        deal = cls(aggregate_id=agg_id)
        deal.apply(evt)
        return deal, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "FxDeal":
        deal = cls(aggregate_id=aggregate_id)
        for e in events:
            deal.apply(e)
        return deal

    # -- commands ----------------------------------------------------------------

    def book(self, *, correlation_id: str) -> FxDealBooked:
        if self.state != DealState.QUOTED:
            raise FxError(f"can only book a QUOTED deal (state={self.state.value})")
        evt = FxDealBooked(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    def confirm(
        self, *, external_reference: str = "", correlation_id: str
    ) -> FxDealConfirmed:
        if self.state != DealState.BOOKED:
            raise FxError(f"can only confirm a BOOKED deal (state={self.state.value})")
        evt = FxDealConfirmed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            external_reference=external_reference,
        )
        self.apply(evt)
        return evt

    def propose_settlement(
        self, *, runbook_id: str, correlation_id: str
    ) -> FxDealSettlementProposed:
        """Confirmed deal -> PROPOSE settlement. Never settles here."""
        if self.state != DealState.CONFIRMED:
            raise FxError("settlement can only be proposed for a CONFIRMED deal")
        evt = FxDealSettlementProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            notional=self.notional.to_dict(),
            counter_amount=self.counter_amount.to_dict(),
            value_date=self.value_date.isoformat(),
        )
        self.apply(evt)
        return evt

    def cancel(self, *, reason: str, correlation_id: str) -> FxDealCancelled:
        if self.state not in (DealState.QUOTED, DealState.BOOKED):
            raise FxError(
                f"can only cancel before confirmation (state={self.state.value})"
            )
        evt = FxDealCancelled(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    # -- application -------------------------------------------------------------

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise FxError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_FxDealQuoted(self, e: FxDealQuoted) -> None:
        self.state = DealState.QUOTED
        self.pair = e.pair
        self.side = DealSide(e.side)
        self.deal_type = DealType(e.deal_type)
        self.tenor = e.tenor
        self.notional = Money.from_dict(e.notional)
        self.rate = parse_rate(e.rate)
        self.counter_amount = Money.from_dict(e.counter_amount)
        self.trade_date = date.fromisoformat(e.trade_date)
        self.value_date = date.fromisoformat(e.value_date)
        self.counterparty = e.counterparty
        self.book_id = e.book_id

    def _apply_FxDealBooked(self, e: FxDealBooked) -> None:
        self.state = DealState.BOOKED

    def _apply_FxDealConfirmed(self, e: FxDealConfirmed) -> None:
        self.state = DealState.CONFIRMED
        self.external_reference = e.external_reference

    def _apply_FxDealSettlementProposed(self, e: FxDealSettlementProposed) -> None:
        self.state = DealState.SETTLEMENT_PROPOSED
        self.runbook_id = e.runbook_id

    def _apply_FxDealCancelled(self, e: FxDealCancelled) -> None:
        self.state = DealState.CANCELLED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "dealId": self.aggregate_id,
            "state": self.state.value,
            "pair": self.pair,
            "side": self.side.value,
            "dealType": self.deal_type.value,
            "tenor": self.tenor,
            "notional": self.notional.to_dict() if self.notional else None,
            "rate": str(self.rate) if self.rate is not None else None,
            "counterAmount": (
                self.counter_amount.to_dict() if self.counter_amount else None
            ),
            "tradeDate": self.trade_date.isoformat() if self.trade_date else None,
            "valueDate": self.value_date.isoformat() if self.value_date else None,
            "counterparty": self.counterparty,
            "bookId": self.book_id,
            "externalReference": self.external_reference,
            "runbookId": self.runbook_id,
            "version": self.version,
        }


# --------------------------------------------------------------------------- TradingBook


@dataclass
class TradingBook:
    aggregate_id: str
    state: BookState = BookState.ACTIVE
    name: str = ""
    base_currency: str = ""
    positions: Dict[str, Decimal] = field(default_factory=dict)
    limits: Dict[str, Decimal] = field(default_factory=dict)
    version: int = 0

    @classmethod
    def open(
        cls,
        *,
        name: str,
        base_currency: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[TradingBook, BookOpened]":
        if not name:
            raise FxError("book name is required")
        bc = (base_currency or "").upper()
        from money import CURRENCY_MINOR_UNITS

        if bc not in CURRENCY_MINOR_UNITS:
            raise FxError(f"unsupported base currency {base_currency!r}")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = BookOpened(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            name=name,
            base_currency=bc,
        )
        book = cls(aggregate_id=agg_id)
        book.apply(evt)
        return book, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "TradingBook":
        book = cls(aggregate_id=aggregate_id)
        for e in events:
            book.apply(e)
        return book

    # -- commands ----------------------------------------------------------------

    def set_limit(
        self, *, currency: str, limit: "str | Decimal", correlation_id: str
    ) -> BookLimitSet:
        if self.state != BookState.ACTIVE:
            raise FxError("cannot set a limit on a suspended book")
        cur = (currency or "").upper()
        from money import CURRENCY_MINOR_UNITS

        if cur not in CURRENCY_MINOR_UNITS:
            raise FxError(f"unsupported currency {currency!r}")
        lim = _to_decimal(limit, "limit")
        if lim < 0:
            raise FxError("limit must be non-negative (absolute net exposure cap)")
        evt = BookLimitSet(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            currency=cur,
            limit=str(lim),
        )
        self.apply(evt)
        return evt

    def apply_deal(self, *, deal: "FxDeal", correlation_id: str) -> BookDealApplied:
        """Fold a confirmed deal into the book's net positions (fail-closed on breach)."""
        if self.state != BookState.ACTIVE:
            raise FxError("cannot apply a deal to a suspended book")
        if deal.state not in (DealState.CONFIRMED, DealState.SETTLEMENT_PROPOSED):
            raise FxError("only a CONFIRMED deal can be applied to a book")
        cp = CurrencyPair.parse(deal.pair)
        notional = deal.notional.amount
        counter = deal.counter_amount.amount
        if deal.side == DealSide.BUY:  # buy base, sell quote
            base_delta, quote_delta = notional, -counter
        else:  # sell base, buy quote
            base_delta, quote_delta = -notional, counter
        # Guard against breaching either currency's limit BEFORE recording.
        self._guard_limit(cp.base, self.positions.get(cp.base, Decimal(0)) + base_delta)
        self._guard_limit(
            cp.quote, self.positions.get(cp.quote, Decimal(0)) + quote_delta
        )
        evt = BookDealApplied(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            deal_id=deal.aggregate_id,
            pair=cp.code,
            side=deal.side.value,
            base_delta=str(base_delta),
            quote_delta=str(quote_delta),
            base_currency=cp.base,
            quote_currency=cp.quote,
        )
        self.apply(evt)
        return evt

    def _guard_limit(self, currency: str, new_position: Decimal) -> None:
        limit = self.limits.get(currency)
        if limit is not None and abs(new_position) > limit:
            raise FxError(
                f"deal would breach {currency} limit: |{new_position}| > {limit}"
            )

    def propose_rebalance(
        self, *, runbook_id: str, correlation_id: str
    ) -> BookRebalanceProposed:
        """PROPOSE flattening non-zero positions. Never moves value here."""
        if self.state != BookState.ACTIVE:
            raise FxError("cannot rebalance a suspended book")
        nonzero = {c: str(v) for c, v in self.positions.items() if v != 0}
        if not nonzero:
            raise FxError("nothing to rebalance — all positions are flat")
        evt = BookRebalanceProposed(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            runbook_id=runbook_id,
            positions=nonzero,
        )
        self.apply(evt)
        return evt

    def suspend(self, *, reason: str, correlation_id: str) -> BookSuspended:
        if self.state != BookState.ACTIVE:
            raise FxError("book is not active")
        evt = BookSuspended(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def reactivate(self, *, correlation_id: str) -> BookReactivated:
        if self.state != BookState.SUSPENDED:
            raise FxError("book is not suspended")
        evt = BookReactivated(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id
        )
        self.apply(evt)
        return evt

    # -- application -------------------------------------------------------------

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise FxError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_BookOpened(self, e: BookOpened) -> None:
        self.state = BookState.ACTIVE
        self.name = e.name
        self.base_currency = e.base_currency

    def _apply_BookLimitSet(self, e: BookLimitSet) -> None:
        self.limits[e.currency] = Decimal(e.limit)

    def _apply_BookDealApplied(self, e: BookDealApplied) -> None:
        self.positions[e.base_currency] = self.positions.get(
            e.base_currency, Decimal(0)
        ) + Decimal(e.base_delta)
        self.positions[e.quote_currency] = self.positions.get(
            e.quote_currency, Decimal(0)
        ) + Decimal(e.quote_delta)

    def _apply_BookRebalanceProposed(self, e: BookRebalanceProposed) -> None:
        # Proposal only — positions are unchanged until a gated runbook executes.
        pass

    def _apply_BookSuspended(self, e: BookSuspended) -> None:
        self.state = BookState.SUSPENDED

    def _apply_BookReactivated(self, e: BookReactivated) -> None:
        self.state = BookState.ACTIVE

    def snapshot(self) -> Dict[str, Any]:
        return {
            "bookId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "baseCurrency": self.base_currency,
            "positions": {c: str(v) for c, v in self.positions.items()},
            "limits": {c: str(v) for c, v in self.limits.items()},
            "version": self.version,
        }


# --------------------------------------------------------------------------- RateCard


@dataclass
class RateCard:
    aggregate_id: str
    state: CardState = CardState.DRAFT
    name: str = ""
    base_currency: str = ""
    quotes: Dict[str, Decimal] = field(default_factory=dict)
    version: int = 0

    @classmethod
    def create(
        cls,
        *,
        name: str,
        base_currency: str,
        correlation_id: str,
        aggregate_id: Optional[str] = None,
    ) -> "Tuple[RateCard, RateCardCreated]":
        if not name:
            raise FxError("rate card name is required")
        bc = (base_currency or "").upper()
        from money import CURRENCY_MINOR_UNITS

        if bc not in CURRENCY_MINOR_UNITS:
            raise FxError(f"unsupported base currency {base_currency!r}")
        agg_id = aggregate_id or str(uuid.uuid4())
        evt = RateCardCreated(
            aggregate_id=agg_id,
            correlation_id=correlation_id,
            name=name,
            base_currency=bc,
        )
        card = cls(aggregate_id=agg_id)
        card.apply(evt)
        return card, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "RateCard":
        card = cls(aggregate_id=aggregate_id)
        for e in events:
            card.apply(e)
        return card

    # -- commands ----------------------------------------------------------------

    def add_quote(
        self, *, pair: str, rate: "str | Decimal", correlation_id: str
    ) -> RateCardQuoteAdded:
        if self.state != CardState.DRAFT:
            raise FxError("quotes can only be added to a DRAFT rate card")
        try:
            cp = CurrencyPair.parse(pair)
            dec_rate = parse_rate(rate)
        except FxRateError as exc:
            raise FxError(str(exc)) from exc
        evt = RateCardQuoteAdded(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            pair=cp.code,
            rate=str(dec_rate),
        )
        self.apply(evt)
        return evt

    def publish(self, *, correlation_id: str) -> RateCardPublished:
        if self.state != CardState.DRAFT:
            raise FxError("only a DRAFT rate card can be published")
        if not self.quotes:
            raise FxError("cannot publish a rate card with no quotes")
        evt = RateCardPublished(
            aggregate_id=self.aggregate_id,
            correlation_id=correlation_id,
            quote_count=len(self.quotes),
        )
        self.apply(evt)
        return evt

    def supersede(self, *, reason: str, correlation_id: str) -> RateCardSuperseded:
        if self.state != CardState.PUBLISHED:
            raise FxError("only a PUBLISHED rate card can be superseded")
        evt = RateCardSuperseded(
            aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason
        )
        self.apply(evt)
        return evt

    def rate_for(self, pair: str) -> Decimal:
        """Return the rate for a pair, deriving a cross rate if not directly quoted."""
        try:
            cp = CurrencyPair.parse(pair)
            return derive_rate(cp, {k: str(v) for k, v in self.quotes.items()})
        except FxRateError as exc:
            raise FxError(str(exc)) from exc

    # -- application -------------------------------------------------------------

    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise FxError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_RateCardCreated(self, e: RateCardCreated) -> None:
        self.state = CardState.DRAFT
        self.name = e.name
        self.base_currency = e.base_currency

    def _apply_RateCardQuoteAdded(self, e: RateCardQuoteAdded) -> None:
        self.quotes[e.pair] = Decimal(e.rate)

    def _apply_RateCardPublished(self, e: RateCardPublished) -> None:
        self.state = CardState.PUBLISHED

    def _apply_RateCardSuperseded(self, e: RateCardSuperseded) -> None:
        self.state = CardState.SUPERSEDED

    def snapshot(self) -> Dict[str, Any]:
        return {
            "cardId": self.aggregate_id,
            "state": self.state.value,
            "name": self.name,
            "baseCurrency": self.base_currency,
            "quotes": {p: str(r) for p, r in self.quotes.items()},
            "version": self.version,
        }


# --------------------------------------------------------------------------- helpers


def _to_decimal(value: "str | int | Decimal", label: str) -> Decimal:
    if isinstance(value, float):
        raise FxError(f"{label} must not be a float (precision loss)")
    try:
        dec = Decimal(str(value))
    except Exception as exc:
        raise FxError(f"invalid {label}: {value!r}") from exc
    if dec != dec:  # NaN
        raise FxError(f"{label} is NaN")
    return dec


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
