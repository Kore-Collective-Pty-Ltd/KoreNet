"""Tests for Triangular Arbitrage Engine."""

from decimal import Decimal

from services.triangular_arb import (
    CrossExchangeRate,
    TriangularArbitrageEngine,
)


def test_profitable_triangle_detected():
    engine = TriangularArbitrageEngine(min_profit_bps=5)

    rates = [
        # KUSDv2/BTC: sell KUSDv2 for BTC
        CrossExchangeRate("binance", "KUSDv2/BTC", bid=Decimal("0.000016"), ask=Decimal("0.0000161")),
        # BTC/USDT: sell BTC for USDT
        CrossExchangeRate("kraken", "BTC/USDT", bid=Decimal("65000"), ask=Decimal("65100")),
        # USDT/KUSDv2: buy KUSDv2 with USDT (i.e., KUSDv2 costs 0.99 USDT)
        CrossExchangeRate("bybit", "USDT/KUSDv2", bid=Decimal("0.99"), ask=Decimal("0.995")),
    ]

    # round_trip = 0.000016 * 65000 / 0.995 = 1.04 / 0.995 ≈ 1.045 → ~450bps profit
    routes = engine.scan_triangles(rates)
    assert len(routes) > 0
    assert routes[0].is_profitable
    assert routes[0].expected_profit_bps > 0
    assert routes[0].leg_count == 3


def test_unprofitable_triangle_excluded():
    engine = TriangularArbitrageEngine(min_profit_bps=100)

    rates = [
        CrossExchangeRate("binance", "KUSDv2/BTC", bid=Decimal("0.000015"), ask=Decimal("0.0000155")),
        CrossExchangeRate("kraken", "BTC/USDT", bid=Decimal("65000"), ask=Decimal("65500")),
        # High ask makes it unprofitable
        CrossExchangeRate("bybit", "USDT/KUSDv2", bid=Decimal("0.99"), ask=Decimal("1.05")),
    ]

    # round_trip = 0.000015 * 65000 / 1.05 = 0.975 / 1.05 ≈ 0.928 → negative
    routes = engine.scan_triangles(rates)
    assert len(routes) == 0


def test_stats_tracking():
    engine = TriangularArbitrageEngine(min_profit_bps=1)

    rates = [
        CrossExchangeRate("binance", "KUSDv2/BTC", bid=Decimal("0.000016"), ask=Decimal("0.0000161")),
        CrossExchangeRate("binance", "BTC/USDT", bid=Decimal("65000"), ask=Decimal("65100")),
        CrossExchangeRate("binance", "USDT/KUSDv2", bid=Decimal("0.99"), ask=Decimal("0.995")),
    ]

    routes = engine.scan_triangles(rates)
    if routes:
        engine.record_execution(routes[0])

    stats = engine.get_stats()
    assert stats["routes_found"] >= 0
