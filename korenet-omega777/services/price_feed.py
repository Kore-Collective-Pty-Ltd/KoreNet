"""Real-time WebSocket Price Feed — Aggregates live prices from all exchanges.

Provides the price data that the arbitrage engine and routing engine consume.
Feeds directly into the NAV Oracle for reserve valuation.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class PriceTick:
    exchange: str
    symbol: str
    bid: Decimal
    ask: Decimal
    last: Decimal
    volume_24h: Decimal
    timestamp: float = field(default_factory=time.time)

    @property
    def mid(self) -> Decimal:
        return (self.bid + self.ask) / 2

    @property
    def spread_bps(self) -> int:
        if self.bid == 0:
            return 0
        return int((self.ask - self.bid) / self.bid * 10000)


@dataclass
class AggregatedPrice:
    symbol: str
    vwap: Decimal  # volume-weighted average price
    best_bid: Decimal
    best_ask: Decimal
    best_bid_exchange: str
    best_ask_exchange: str
    total_volume_24h: Decimal
    exchange_count: int
    timestamp: float


class PriceFeedAggregator:
    """Aggregates real-time prices from all connected exchanges.

    Produces:
    - VWAP (volume-weighted average price) across all venues
    - Best bid/ask with venue attribution
    - Staleness detection per exchange
    """

    def __init__(self, staleness_threshold_s: float = 10.0) -> None:
        self._staleness_s = staleness_threshold_s
        self._ticks: dict[str, dict[str, PriceTick]] = {}  # symbol → {exchange → tick}
        self._callbacks: list = []

    def on_tick(self, tick: PriceTick) -> None:
        """Process incoming price tick from an exchange."""
        if tick.symbol not in self._ticks:
            self._ticks[tick.symbol] = {}
        self._ticks[tick.symbol][tick.exchange] = tick

    def get_aggregated(self, symbol: str) -> AggregatedPrice | None:
        """Get aggregated price across all exchanges for a symbol."""
        ticks = self._ticks.get(symbol, {})
        if not ticks:
            return None

        now = time.time()
        fresh_ticks = [
            t for t in ticks.values()
            if (now - t.timestamp) < self._staleness_s
        ]

        if not fresh_ticks:
            logger.warning("all_ticks_stale", symbol=symbol)
            return None

        # VWAP calculation
        total_volume = sum(t.volume_24h for t in fresh_ticks)
        if total_volume > 0:
            vwap = sum(t.mid * t.volume_24h for t in fresh_ticks) / total_volume
        else:
            vwap = sum(t.mid for t in fresh_ticks) / Decimal(len(fresh_ticks))

        # Best bid/ask
        best_bid_tick = max(fresh_ticks, key=lambda t: t.bid)
        best_ask_tick = min(fresh_ticks, key=lambda t: t.ask)

        return AggregatedPrice(
            symbol=symbol,
            vwap=vwap,
            best_bid=best_bid_tick.bid,
            best_ask=best_ask_tick.ask,
            best_bid_exchange=best_bid_tick.exchange,
            best_ask_exchange=best_ask_tick.exchange,
            total_volume_24h=total_volume,
            exchange_count=len(fresh_ticks),
            timestamp=now,
        )

    def get_all_symbols(self) -> list[str]:
        return list(self._ticks.keys())

    def get_exchange_prices(self, symbol: str) -> list[PriceTick]:
        """Get all exchange prices for routing engine consumption."""
        ticks = self._ticks.get(symbol, {})
        now = time.time()
        return [t for t in ticks.values() if (now - t.timestamp) < self._staleness_s]


class WebSocketFeedManager:
    """Manages WebSocket connections to all exchanges for real-time data."""

    def __init__(self, aggregator: PriceFeedAggregator) -> None:
        self._aggregator = aggregator
        self._connections: dict[str, bool] = {}
        self._running = False

    async def connect_all(self, exchanges: list[str]) -> None:
        """Connect to all exchange WebSocket feeds."""
        self._running = True
        tasks = [self._connect_exchange(ex) for ex in exchanges]
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _connect_exchange(self, exchange: str) -> None:
        """Connect to a single exchange WebSocket feed."""
        self._connections[exchange] = True
        logger.info("ws_connected", exchange=exchange)

        while self._running and self._connections.get(exchange):
            # In production: parse WebSocket frames and emit PriceTick
            await asyncio.sleep(1)

    def disconnect_all(self) -> None:
        self._running = False
        self._connections.clear()
        logger.info("ws_all_disconnected")
