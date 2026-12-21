"""Tests for Price Feed Aggregator."""

import time
from decimal import Decimal

from services.price_feed import PriceFeedAggregator, PriceTick


def test_single_exchange_aggregation():
    agg = PriceFeedAggregator(staleness_threshold_s=60)
    agg.on_tick(PriceTick(
        exchange="binance",
        symbol="KUSDv2/USDC",
        bid=Decimal("1.00"),
        ask=Decimal("1.01"),
        last=Decimal("1.005"),
        volume_24h=Decimal("5_000_000"),
        timestamp=time.time(),
    ))

    result = agg.get_aggregated("KUSDv2/USDC")
    assert result is not None
    assert result.best_bid == Decimal("1.00")
    assert result.best_ask == Decimal("1.01")
    assert result.exchange_count == 1


def test_multi_exchange_vwap():
    agg = PriceFeedAggregator(staleness_threshold_s=60)
    now = time.time()

    agg.on_tick(PriceTick("binance", "KUSDv2/USDC", Decimal("1.00"), Decimal("1.01"),
                           Decimal("1.005"), Decimal("3_000_000"), now))
    agg.on_tick(PriceTick("kraken", "KUSDv2/USDC", Decimal("0.99"), Decimal("1.02"),
                           Decimal("1.005"), Decimal("1_000_000"), now))

    result = agg.get_aggregated("KUSDv2/USDC")
    assert result is not None
    assert result.exchange_count == 2
    # Best bid should be from binance (1.00 > 0.99)
    assert result.best_bid_exchange == "binance"
    # Best ask should be from binance (1.01 < 1.02)
    assert result.best_ask_exchange == "binance"
    # VWAP should be weighted toward binance (higher volume)
    assert result.vwap > Decimal("0.99") and result.vwap < Decimal("1.02")


def test_stale_ticks_excluded():
    agg = PriceFeedAggregator(staleness_threshold_s=5)
    old_time = time.time() - 100  # 100 seconds ago

    agg.on_tick(PriceTick("binance", "KUSDv2/USDC", Decimal("1.00"), Decimal("1.01"),
                           Decimal("1.005"), Decimal("1_000_000"), old_time))

    result = agg.get_aggregated("KUSDv2/USDC")
    assert result is None  # All stale


def test_best_bid_ask_routing():
    agg = PriceFeedAggregator(staleness_threshold_s=60)
    now = time.time()

    agg.on_tick(PriceTick("binance", "KUSDv2/USDC", Decimal("1.02"), Decimal("1.05"),
                           Decimal("1.03"), Decimal("2_000_000"), now))
    agg.on_tick(PriceTick("kraken", "KUSDv2/USDC", Decimal("1.01"), Decimal("1.03"),
                           Decimal("1.02"), Decimal("1_000_000"), now))
    agg.on_tick(PriceTick("bybit", "KUSDv2/USDC", Decimal("1.00"), Decimal("1.02"),
                           Decimal("1.01"), Decimal("500_000"), now))

    result = agg.get_aggregated("KUSDv2/USDC")
    # Best bid: binance at 1.02
    assert result.best_bid_exchange == "binance"
    assert result.best_bid == Decimal("1.02")
    # Best ask: bybit at 1.02
    assert result.best_ask_exchange == "bybit"
    assert result.best_ask == Decimal("1.02")
