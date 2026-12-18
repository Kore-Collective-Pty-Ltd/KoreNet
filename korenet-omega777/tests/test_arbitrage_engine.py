"""Tests for Omega777 Arbitrage Engine."""

from decimal import Decimal

from services.arbitrage_engine import (
    ArbDirection,
    ArbitrageEngine,
    ExchangePrice,
)


def test_mint_and_sell_when_price_above_nav():
    engine = ArbitrageEngine(min_spread_bps=10)
    nav = Decimal("1.00")
    prices = [
        ExchangePrice("binance", bid=Decimal("1.02"), ask=Decimal("1.03"), depth_usd=Decimal("1_000_000")),
    ]

    opps = engine.scan_opportunities(nav, prices)
    assert len(opps) == 1
    assert opps[0].direction == ArbDirection.MINT_AND_SELL
    assert opps[0].exchange == "binance"


def test_buy_and_burn_when_price_below_nav():
    engine = ArbitrageEngine(min_spread_bps=10)
    nav = Decimal("1.00")
    prices = [
        ExchangePrice("kraken", bid=Decimal("0.97"), ask=Decimal("0.98"), depth_usd=Decimal("500_000")),
    ]

    opps = engine.scan_opportunities(nav, prices)
    assert len(opps) == 1
    assert opps[0].direction == ArbDirection.BUY_AND_BURN


def test_no_opportunity_within_spread():
    engine = ArbitrageEngine(min_spread_bps=10)
    nav = Decimal("1.00")
    prices = [
        ExchangePrice("coinbase", bid=Decimal("0.999"), ask=Decimal("1.001"), depth_usd=Decimal("1_000_000")),
    ]

    opps = engine.scan_opportunities(nav, prices)
    assert len(opps) == 0
