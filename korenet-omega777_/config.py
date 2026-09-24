"""Shared configuration for Omega777 services."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal


@dataclass(frozen=True)
class ExchangeConfig:
    name: str
    api_base: str
    ws_base: str
    weight: float = 1.0


EXCHANGES: list[ExchangeConfig] = [
    ExchangeConfig("binance", "https://api.binance.com", "wss://stream.binance.com"),
    ExchangeConfig("kraken", "https://api.kraken.com", "wss://ws.kraken.com"),
    ExchangeConfig("coinbase", "https://api.coinbase.com", "wss://ws-feed.exchange.coinbase.com"),
    ExchangeConfig("bybit", "https://api.bybit.com", "wss://stream.bybit.com"),
]


@dataclass
class MonetaryConfig:
    max_slippage_bps: int = 50
    max_order_size_usd: Decimal = Decimal("10_000_000")
    nav_staleness_threshold_s: int = 30
    arb_min_spread_bps: int = 10
    reserve_ratio_min: Decimal = Decimal("1.0")


@dataclass
class CapitalAllocation:
    liquidity_usd: Decimal = Decimal("30_000_000")
    corridors_usd: Decimal = Decimal("25_000_000")
    sovereigns_usd: Decimal = Decimal("20_000_000")
    reserve_pool_usd: Decimal = Decimal("15_000_000")
    ai_arbitrage_usd: Decimal = Decimal("10_000_000")

    @property
    def total(self) -> Decimal:
        return (
            self.liquidity_usd
            + self.corridors_usd
            + self.sovereigns_usd
            + self.reserve_pool_usd
            + self.ai_arbitrage_usd
        )


@dataclass
class Omega777Config:
    monetary: MonetaryConfig = field(default_factory=MonetaryConfig)
    capital: CapitalAllocation = field(default_factory=CapitalAllocation)
    exchanges: list[ExchangeConfig] = field(default_factory=lambda: list(EXCHANGES))

    @staticmethod
    def from_env() -> "Omega777Config":
        return Omega777Config(
            monetary=MonetaryConfig(
                max_slippage_bps=int(os.getenv("OMEGA_MAX_SLIPPAGE_BPS", "50")),
                max_order_size_usd=Decimal(os.getenv("OMEGA_MAX_ORDER_USD", "10000000")),
                nav_staleness_threshold_s=int(os.getenv("OMEGA_NAV_STALENESS_S", "30")),
                arb_min_spread_bps=int(os.getenv("OMEGA_ARB_MIN_SPREAD_BPS", "10")),
            )
        )
