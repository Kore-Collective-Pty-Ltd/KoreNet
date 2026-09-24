"""Arbitrage Bot — Continuous NAV-price convergence loop.

Loop:
1. Fetch NAV from oracle
2. Fetch global prices from all exchanges
3. If price > NAV: mint KUSDv2, sell on best exchange
4. If price < NAV: buy from cheapest exchange, burn supply
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import structlog

from ..services.arbitrage_engine import ArbitrageEngine, ArbDirection, ExchangePrice
from ..services.execution_engine import ExecutionEngine, ExecutionOrder
from ..services.monetary_controller import MonetaryController
from ..services.nav_oracle import NAVOracle

logger = structlog.get_logger(__name__)


class ArbitrageBot:
    """Automated arbitrage bot enforcing KUSDv2 price = NAV."""

    def __init__(
        self,
        nav_oracle: NAVOracle,
        arb_engine: ArbitrageEngine,
        monetary_controller: MonetaryController,
        execution_engine: ExecutionEngine,
        interval_s: float = 5.0,
    ) -> None:
        self._nav_oracle = nav_oracle
        self._arb_engine = arb_engine
        self._monetary = monetary_controller
        self._execution = execution_engine
        self._interval_s = interval_s
        self._running = False
        self._cycles = 0

    async def run(self) -> None:
        """Main arbitrage loop."""
        self._running = True
        logger.info("arbitrage_bot_started", interval_s=self._interval_s)

        while self._running:
            try:
                await self._cycle()
            except Exception as e:
                logger.error("arbitrage_bot_error", error=str(e))
            await asyncio.sleep(self._interval_s)

    async def _cycle(self) -> None:
        self._cycles += 1

        if self._nav_oracle.is_stale:
            logger.warning("nav_stale_skipping_arb_cycle")
            return

        nav = self._nav_oracle.current_nav
        # In production, prices would be fetched from exchange clients
        # Here we define the interface contract
        prices: list[ExchangePrice] = []  # populated by exchange feeds

        opportunities = self._arb_engine.scan_opportunities(nav, prices)

        for opp in opportunities[:3]:  # execute top 3 opportunities
            if opp.direction == ArbDirection.MINT_AND_SELL:
                # Mint → sell on exchange
                order = ExecutionOrder(
                    exchange=opp.exchange,
                    symbol="KUSDv2/USDC",
                    side="sell",
                    qty=opp.recommended_size_usd,
                )
                result = await self._execution.execute(order)
                if result.success:
                    self._arb_engine.record_execution(opp)

            elif opp.direction == ArbDirection.BUY_AND_BURN:
                # Buy from exchange → burn
                order = ExecutionOrder(
                    exchange=opp.exchange,
                    symbol="KUSDv2/USDC",
                    side="buy",
                    qty=opp.recommended_size_usd,
                )
                result = await self._execution.execute(order)
                if result.success:
                    self._arb_engine.record_execution(opp)

    def stop(self) -> None:
        self._running = False
        logger.info("arbitrage_bot_stopped", cycles=self._cycles)


def main() -> None:
    """Entrypoint: python -m omega777.bots.arbitrage_bot"""
    import os

    from ..config import Omega777Config

    config = Omega777Config.from_env()
    interval_s = float(os.getenv("BOT_INTERVAL_S", "5"))

    nav_oracle = NAVOracle(staleness_threshold_s=config.monetary.nav_staleness_threshold_s)
    arb_engine = ArbitrageEngine(min_spread_bps=config.monetary.arb_min_spread_bps)
    monetary = MonetaryController(reserve_ratio_min=config.monetary.reserve_ratio_min)
    execution = ExecutionEngine(max_order_size_usd=config.monetary.max_order_size_usd)

    bot = ArbitrageBot(nav_oracle, arb_engine, monetary, execution, interval_s=interval_s)
    try:
        asyncio.run(bot.run())
    except KeyboardInterrupt:
        bot.stop()


if __name__ == "__main__":
    main()
