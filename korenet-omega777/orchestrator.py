"""Omega777 Orchestrator — Main entry point that wires all services together.

This is the master orchestrator implementing the continuous monetary loop:
Liquidity → Trade → Demand → Reserves → NAV ↑ → Expansion

Execution Playbook:
  DAY 1–7:   Deploy liquidity, activate arbitrage, stabilise price
  WEEK 2–4:  Launch corridors, real trades
  WEEK 4–8:  Expand to Asia, scale volume
  MONTH 2–3: Onboard sovereign, reserves allocated
  MONTH 3–6: Reserve pool active, multi-asset backing
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import structlog

from .config import Omega777Config
from .services.arbitrage_engine import ArbitrageEngine
from .services.capital_engine import CapitalEngine, FeeSource
from .services.corridor_engine import CorridorEngine
from .services.execution_engine import ExecutionEngine
from .services.global_bloc_expansion import GlobalBlocExpansion
from .services.liquidity_engine import LiquidityEngine
from .services.monetary_controller import MonetaryController
from .services.nav_oracle import NAVOracle
from .services.reserve_pool import ReservePool
from .services.risk_controller import RiskController
from .services.routing_engine import SmartRoutingEngine
from .services.sovereign_onboarding import SovereignOnboardingEngine
from .services.treasury_engine import TreasuryEngine
from .bots.arbitrage_bot import ArbitrageBot
from .bots.liquidity_bot import LiquidityBot
from .bots.routing_bot import RoutingBot

logger = structlog.get_logger(__name__)


class Omega777Orchestrator:
    """Master orchestrator for the Sovereign Monetary Operating System.

    Wires all 13 services + 3 bots into a continuous monetary loop.
    """

    def __init__(self, config: Omega777Config | None = None) -> None:
        self._config = config or Omega777Config.from_env()

        # Core services
        self.nav_oracle = NAVOracle(
            staleness_threshold_s=self._config.monetary.nav_staleness_threshold_s
        )
        self.monetary_controller = MonetaryController(
            reserve_ratio_min=self._config.monetary.reserve_ratio_min
        )
        self.treasury_engine = TreasuryEngine()
        self.arbitrage_engine = ArbitrageEngine(
            min_spread_bps=self._config.monetary.arb_min_spread_bps
        )
        self.liquidity_engine = LiquidityEngine()
        self.routing_engine = SmartRoutingEngine(
            max_slippage_bps=self._config.monetary.max_slippage_bps
        )
        self.execution_engine = ExecutionEngine(
            max_order_size_usd=self._config.monetary.max_order_size_usd,
            max_slippage_bps=self._config.monetary.max_slippage_bps,
        )
        self.corridor_engine = CorridorEngine()
        self.sovereign_engine = SovereignOnboardingEngine()
        self.reserve_pool = ReservePool()
        self.capital_engine = CapitalEngine()
        self.risk_controller = RiskController(
            max_slippage_bps=self._config.monetary.max_slippage_bps,
            max_order_size_usd=self._config.monetary.max_order_size_usd,
        )
        self.global_bloc = GlobalBlocExpansion()

        # Bots
        self.arbitrage_bot = ArbitrageBot(
            nav_oracle=self.nav_oracle,
            arb_engine=self.arbitrage_engine,
            monetary_controller=self.monetary_controller,
            execution_engine=self.execution_engine,
        )
        self.liquidity_bot = LiquidityBot(liquidity_engine=self.liquidity_engine)
        self.routing_bot = RoutingBot(routing_engine=self.routing_engine)

    async def start(self) -> None:
        """Start all bots and the monetary loop."""
        logger.info(
            "omega777_starting",
            capital_total=str(self._config.capital.total),
            exchanges=len(self._config.exchanges),
        )

        # Phase 1: Deploy capital allocation
        self._deploy_capital()

        # Start all bots concurrently
        await asyncio.gather(
            self.arbitrage_bot.run(),
            self.liquidity_bot.run(),
            self.routing_bot.run(),
            return_exceptions=True,
        )

    def _deploy_capital(self) -> None:
        """Deploy $100M capital according to allocation."""
        cap = self._config.capital

        # Liquidity → $30M across exchanges
        logger.info("deploying_liquidity", amount_usd=str(cap.liquidity_usd))

        # Corridors → $25M
        self.corridor_engine.activate_corridor("africa-gulf", cap.corridors_usd * Decimal("0.5"))
        self.corridor_engine.activate_corridor("gulf-asia", cap.corridors_usd * Decimal("0.5"))

        # Reserve Pool → $15M
        self.reserve_pool.deposit("fiat", cap.reserve_pool_usd * Decimal("0.4"))
        self.reserve_pool.deposit("btc", cap.reserve_pool_usd * Decimal("0.3"))
        self.reserve_pool.deposit("gold", cap.reserve_pool_usd * Decimal("0.15"))
        self.reserve_pool.deposit("bonds", cap.reserve_pool_usd * Decimal("0.15"))

        # AI/Arbitrage → $10M (funded in execution engine)
        logger.info("capital_deployed", total=str(cap.total))

    def stop(self) -> None:
        """Graceful shutdown."""
        self.arbitrage_bot.stop()
        self.liquidity_bot.stop()
        self.routing_bot.stop()
        logger.info("omega777_stopped")

    def get_system_status(self) -> dict:
        """Complete system status across all services."""
        return {
            "system": "omega777",
            "version": "7.7.7",
            "halted": self.risk_controller.is_halted,
            "risk_level": self.risk_controller.risk_level,
            "nav": self.nav_oracle.get_nav(),
            "monetary": self.monetary_controller.get_status(),
            "treasury": self.treasury_engine.get_portfolio(),
            "arbitrage": self.arbitrage_engine.get_stats(),
            "liquidity": self.liquidity_engine.get_status(),
            "execution": self.execution_engine.get_stats(),
            "corridors": self.corridor_engine.get_status(),
            "sovereign": self.sovereign_engine.get_status(),
            "reserve_pool": self.reserve_pool.get_status(),
            "capital": self.capital_engine.get_status(),
            "blocs": self.global_bloc.get_expansion_status(),
        }
