"""Smart Routing Engine — Multi-exchange order routing for best execution.

For each trade:
1. Fetch order books from all exchanges
2. Evaluate: price, depth, fees, latency
3. Rank: score = best_price + liquidity_depth - fees - slippage
4. Select: single best venue OR split across multiple venues
5. Execute: smart routing (multi-leg), fragmentation if needed
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class VenueBook:
    exchange: str
    best_bid: Decimal
    best_ask: Decimal
    bid_depth_usd: Decimal
    ask_depth_usd: Decimal
    fee_bps: int
    latency_ms: int


@dataclass
class RouteLeg:
    exchange: str
    size_usd: Decimal
    expected_price: Decimal
    expected_slippage_bps: int
    fee_bps: int


@dataclass
class Routeplan:
    side: str  # "buy" | "sell"
    total_size_usd: Decimal
    legs: list[RouteLeg]

    @property
    def venue_count(self) -> int:
        return len(self.legs)

    @property
    def is_split(self) -> bool:
        return len(self.legs) > 1

    @property
    def total_fees_usd(self) -> Decimal:
        return sum(leg.size_usd * Decimal(leg.fee_bps) / Decimal("10000") for leg in self.legs)


class SmartRoutingEngine:
    """Routes orders across exchanges for best execution.

    Supports:
    - Single venue routing
    - Split orders across multiple venues
    - Cross-exchange arbitrage routing
    - Triangular routing (KUSD → BTC → USDT → KUSD)
    """

    def __init__(self, max_slippage_bps: int = 50) -> None:
        self._max_slippage_bps = max_slippage_bps

    def compute_route(self, side: str, size_usd: Decimal, books: list[VenueBook]) -> Routeplan:
        """Compute optimal route for an order across available venues.

        Routing example for 1M KUSDv2 sell:
          Binance liquidity: 600K → route 600K
          Kraken liquidity: 300K → route 300K
          Bybit liquidity: 200K → route 100K (remaining)
        """
        if not books:
            raise ValueError("no venue books available")

        # Score each venue
        scored = self._score_venues(side, books)

        # Allocate order across venues by depth
        legs: list[RouteLeg] = []
        remaining = size_usd

        for venue, _score in scored:
            if remaining <= 0:
                break

            available = venue.bid_depth_usd if side == "sell" else venue.ask_depth_usd
            fill_size = min(remaining, available)

            if fill_size <= 0:
                continue

            # Estimate slippage based on fill ratio
            fill_ratio = fill_size / available if available > 0 else Decimal("1")
            estimated_slippage_bps = int(fill_ratio * 20)  # linear model

            if estimated_slippage_bps > self._max_slippage_bps:
                # Cap at max slippage threshold
                fill_size = available * Decimal(self._max_slippage_bps) / Decimal("20")
                estimated_slippage_bps = self._max_slippage_bps

            price = venue.best_bid if side == "sell" else venue.best_ask

            legs.append(
                RouteLeg(
                    exchange=venue.exchange,
                    size_usd=fill_size,
                    expected_price=price,
                    expected_slippage_bps=estimated_slippage_bps,
                    fee_bps=venue.fee_bps,
                )
            )
            remaining -= fill_size

        if remaining > 0:
            logger.warning("route_partial_fill", unfilled_usd=str(remaining))

        plan = Routeplan(side=side, total_size_usd=size_usd - remaining, legs=legs)
        logger.info(
            "route_computed",
            side=side,
            total_usd=str(plan.total_size_usd),
            venues=plan.venue_count,
            split=plan.is_split,
        )
        return plan

    def _score_venues(self, side: str, books: list[VenueBook]) -> list[tuple[VenueBook, Decimal]]:
        """Score and rank venues: score = price_advantage + depth - fees - latency_penalty."""
        scored: list[tuple[VenueBook, Decimal]] = []

        for book in books:
            price = book.best_bid if side == "sell" else book.best_ask
            depth = book.bid_depth_usd if side == "sell" else book.ask_depth_usd

            # Normalize components
            price_score = price  # higher bid is better for sell, lower ask for buy
            depth_score = depth / Decimal("1_000_000")  # normalize to millions
            fee_penalty = Decimal(book.fee_bps) / Decimal("100")
            latency_penalty = Decimal(book.latency_ms) / Decimal("1000")

            if side == "sell":
                score = price_score + depth_score - fee_penalty - latency_penalty
            else:
                score = -price_score + depth_score - fee_penalty - latency_penalty

            scored.append((book, score))

        scored.sort(key=lambda x: x[1], reverse=True)
        return scored
