"""Routing Bot — Distributed order routing and inventory rebalancing.

Loop:
1. Scan exchanges for best routes
2. Identify optimal execution venues
3. Execute distributed orders
4. Rebalance inventory across exchanges
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import structlog

from ..services.routing_engine import SmartRoutingEngine, VenueBook

logger = structlog.get_logger(__name__)


class RoutingBot:
    """Automated smart routing and inventory rebalancing bot."""

    def __init__(
        self,
        routing_engine: SmartRoutingEngine,
        interval_s: float = 15.0,
        rebalance_threshold_pct: Decimal = Decimal("0.2"),
    ) -> None:
        self._engine = routing_engine
        self._interval_s = interval_s
        self._rebalance_threshold = rebalance_threshold_pct
        self._running = False
        self._cycles = 0
        self._inventory: dict[str, Decimal] = {}  # exchange → balance

    async def run(self) -> None:
        self._running = True
        logger.info("routing_bot_started", interval_s=self._interval_s)

        while self._running:
            try:
                await self._cycle()
            except Exception as e:
                logger.error("routing_bot_error", error=str(e))
            await asyncio.sleep(self._interval_s)

    async def _cycle(self) -> None:
        self._cycles += 1
        # Check inventory balance across exchanges
        await self._check_rebalance()

    async def _check_rebalance(self) -> None:
        """Check if inventory needs rebalancing across exchanges."""
        if not self._inventory:
            return

        total = sum(self._inventory.values())
        if total == 0:
            return

        target_per_exchange = total / Decimal(len(self._inventory))

        for exchange, balance in self._inventory.items():
            deviation = abs(balance - target_per_exchange) / target_per_exchange
            if deviation > self._rebalance_threshold:
                logger.info(
                    "inventory_rebalance_needed",
                    exchange=exchange,
                    balance=str(balance),
                    target=str(target_per_exchange),
                    deviation_pct=str(deviation * 100),
                )

    def update_inventory(self, exchange: str, balance: Decimal) -> None:
        self._inventory[exchange] = balance

    def stop(self) -> None:
        self._running = False
        logger.info("routing_bot_stopped", cycles=self._cycles)


def main() -> None:
    """Entrypoint: python -m omega777.bots.routing_bot"""
    import os

    from ..config import Omega777Config

    config = Omega777Config.from_env()
    interval_s = float(os.getenv("BOT_INTERVAL_S", "15"))

    engine = SmartRoutingEngine(max_slippage_bps=config.monetary.max_slippage_bps)
    bot = RoutingBot(engine, interval_s=interval_s)
    try:
        asyncio.run(bot.run())
    except KeyboardInterrupt:
        bot.stop()


if __name__ == "__main__":
    main()
