"""Arbitrage Engine — NAV-price convergence via cross-exchange arbitrage.

Loop:
1. Fetch NAV
2. Fetch global prices across exchanges
3. If price > NAV: mint KUSDv2, sell on best exchange
4. If price < NAV: buy from cheapest exchange, burn supply
5. Goal: Global price = NAV
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class ArbDirection(str, Enum):
    MINT_AND_SELL = "mint_and_sell"
    BUY_AND_BURN = "buy_and_burn"
    NO_OP = "no_op"


@dataclass
class ArbOpportunity:
    direction: ArbDirection
    exchange: str
    spread_bps: int
    nav: Decimal
    exchange_price: Decimal
    recommended_size_usd: Decimal


@dataclass
class ExchangePrice:
    exchange: str
    bid: Decimal
    ask: Decimal
    depth_usd: Decimal

    @property
    def mid(self) -> Decimal:
        return (self.bid + self.ask) / 2


class ArbitrageEngine:
    """Enforces KUSDv2 price = NAV via arbitrage across exchanges."""

    def __init__(self, min_spread_bps: int = 10, max_position_usd: Decimal = Decimal("5_000_000")) -> None:
        self._min_spread_bps = min_spread_bps
        self._max_position_usd = max_position_usd
        self._executed_arbs: list[ArbOpportunity] = []

    def scan_opportunities(
        self, nav: Decimal, prices: list[ExchangePrice]
    ) -> list[ArbOpportunity]:
        """Scan all exchanges for arbitrage vs NAV."""
        opportunities: list[ArbOpportunity] = []

        for ep in prices:
            spread_bps = int(((ep.mid - nav) / nav) * 10000) if nav > 0 else 0

            if spread_bps > self._min_spread_bps:
                # Price above NAV → mint and sell
                size = min(ep.depth_usd, self._max_position_usd)
                opportunities.append(
                    ArbOpportunity(
                        direction=ArbDirection.MINT_AND_SELL,
                        exchange=ep.exchange,
                        spread_bps=spread_bps,
                        nav=nav,
                        exchange_price=ep.mid,
                        recommended_size_usd=size,
                    )
                )
            elif spread_bps < -self._min_spread_bps:
                # Price below NAV → buy and burn
                size = min(ep.depth_usd, self._max_position_usd)
                opportunities.append(
                    ArbOpportunity(
                        direction=ArbDirection.BUY_AND_BURN,
                        exchange=ep.exchange,
                        spread_bps=abs(spread_bps),
                        nav=nav,
                        exchange_price=ep.mid,
                        recommended_size_usd=size,
                    )
                )

        # Sort by spread (best opportunity first)
        opportunities.sort(key=lambda o: o.spread_bps, reverse=True)
        if opportunities:
            logger.info("arb_opportunities_found", count=len(opportunities), best_spread_bps=opportunities[0].spread_bps)
        return opportunities

    def record_execution(self, opportunity: ArbOpportunity) -> None:
        self._executed_arbs.append(opportunity)
        logger.info(
            "arb_executed",
            direction=opportunity.direction,
            exchange=opportunity.exchange,
            spread_bps=opportunity.spread_bps,
            size_usd=str(opportunity.recommended_size_usd),
        )

    def get_stats(self) -> dict:
        return {
            "total_arbs_executed": len(self._executed_arbs),
            "min_spread_bps": self._min_spread_bps,
            "max_position_usd": str(self._max_position_usd),
        }
