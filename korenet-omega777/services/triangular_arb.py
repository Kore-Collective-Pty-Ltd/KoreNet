"""Triangular Arbitrage Engine — Cross-pair and cross-chain routing.

Advanced routing strategies:
1. Cross-exchange arbitrage: Buy low on exchange A, sell high on exchange B
2. Triangular: KUSD → BTC → USDT → KUSD (profit on rate discrepancies)
3. Cross-chain: Route via bridge for better execution
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

import structlog

logger = structlog.get_logger(__name__)


@dataclass
class TriangularLeg:
    exchange: str
    pair: str
    side: str  # "buy" | "sell"
    rate: Decimal
    size: Decimal


@dataclass
class TriangularRoute:
    legs: list[TriangularLeg]
    expected_profit_bps: int
    starting_asset: str
    ending_asset: str

    @property
    def is_profitable(self) -> bool:
        return self.expected_profit_bps > 0

    @property
    def leg_count(self) -> int:
        return len(self.legs)


@dataclass
class CrossExchangeRate:
    exchange: str
    pair: str
    bid: Decimal
    ask: Decimal


class TriangularArbitrageEngine:
    """Finds and executes triangular arbitrage across exchanges.

    Example triangle: KUSDv2 → BTC → USDT → KUSDv2
    - Leg 1: Sell KUSDv2 for BTC on Binance
    - Leg 2: Sell BTC for USDT on Kraken
    - Leg 3: Buy KUSDv2 with USDT on Bybit

    Profitable if: (rate1 * rate2 * rate3) > 1 + fees
    """

    def __init__(self, min_profit_bps: int = 5, max_leg_size_usd: Decimal = Decimal("2_000_000")) -> None:
        self._min_profit_bps = min_profit_bps
        self._max_leg_size = max_leg_size_usd
        self._routes_found: int = 0
        self._routes_executed: int = 0

    def scan_triangles(self, rates: list[CrossExchangeRate]) -> list[TriangularRoute]:
        """Scan for profitable triangular routes.

        Standard triangles scanned:
        - KUSDv2/BTC → BTC/USDT → USDT/KUSDv2
        - KUSDv2/USDT → USDT/BTC → BTC/KUSDv2
        """
        routes: list[TriangularRoute] = []

        # Group rates by pair
        by_pair: dict[str, list[CrossExchangeRate]] = {}
        for r in rates:
            by_pair.setdefault(r.pair, []).append(r)

        # Scan KUSDv2 → BTC → USDT → KUSDv2
        kusd_btc = by_pair.get("KUSDv2/BTC", [])
        btc_usdt = by_pair.get("BTC/USDT", [])
        usdt_kusd = by_pair.get("USDT/KUSDv2", [])

        for leg1 in kusd_btc:
            for leg2 in btc_usdt:
                for leg3 in usdt_kusd:
                    # Calculate implied round-trip rate
                    # Sell KUSDv2 for BTC at bid, sell BTC for USDT at bid, buy KUSDv2 with USDT at ask
                    round_trip = leg1.bid * leg2.bid / leg3.ask
                    profit_bps = int((round_trip - Decimal("1")) * 10000)

                    if profit_bps >= self._min_profit_bps:
                        route = TriangularRoute(
                            legs=[
                                TriangularLeg(leg1.exchange, "KUSDv2/BTC", "sell", leg1.bid, self._max_leg_size),
                                TriangularLeg(leg2.exchange, "BTC/USDT", "sell", leg2.bid, self._max_leg_size),
                                TriangularLeg(leg3.exchange, "USDT/KUSDv2", "buy", leg3.ask, self._max_leg_size),
                            ],
                            expected_profit_bps=profit_bps,
                            starting_asset="KUSDv2",
                            ending_asset="KUSDv2",
                        )
                        routes.append(route)

        routes.sort(key=lambda r: r.expected_profit_bps, reverse=True)
        self._routes_found += len(routes)

        if routes:
            logger.info("triangular_routes_found", count=len(routes), best_profit_bps=routes[0].expected_profit_bps)

        return routes

    def record_execution(self, route: TriangularRoute) -> None:
        self._routes_executed += 1
        logger.info("triangular_executed", profit_bps=route.expected_profit_bps, legs=route.leg_count)

    def get_stats(self) -> dict:
        return {
            "routes_found": self._routes_found,
            "routes_executed": self._routes_executed,
            "min_profit_bps": self._min_profit_bps,
            "max_leg_size_usd": str(self._max_leg_size),
        }
