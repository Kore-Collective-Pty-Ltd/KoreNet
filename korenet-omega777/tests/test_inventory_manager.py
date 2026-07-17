"""Tests for Exchange Inventory Manager."""

from decimal import Decimal

from services.inventory_manager import ExchangeInventoryManager


def test_update_and_query_balance():
    mgr = ExchangeInventoryManager()
    mgr.update_balance("binance", "KUSDv2", Decimal("5_000_000"), Decimal("4_000_000"), Decimal("1_000_000"))

    bal = mgr.get_balance("binance", "KUSDv2")
    assert bal is not None
    assert bal.total == Decimal("5_000_000")
    assert bal.available == Decimal("4_000_000")
    assert bal.utilization_pct == Decimal("20")


def test_total_across_exchanges():
    mgr = ExchangeInventoryManager()
    mgr.update_balance("binance", "KUSDv2", Decimal("3_000_000"), Decimal("3_000_000"), Decimal("0"))
    mgr.update_balance("kraken", "KUSDv2", Decimal("2_000_000"), Decimal("2_000_000"), Decimal("0"))
    mgr.update_balance("bybit", "KUSDv2", Decimal("1_000_000"), Decimal("1_000_000"), Decimal("0"))

    assert mgr.get_total_by_asset("KUSDv2") == Decimal("6_000_000")
    assert mgr.get_available_by_asset("KUSDv2") == Decimal("6_000_000")


def test_rebalance_signal_on_skew():
    mgr = ExchangeInventoryManager(rebalance_threshold_pct=Decimal("20"))
    # Heavy skew: binance has 90%, others have almost nothing
    mgr.update_balance("binance", "USDC", Decimal("9_000_000"), Decimal("9_000_000"), Decimal("0"))
    mgr.update_balance("kraken", "USDC", Decimal("500_000"), Decimal("500_000"), Decimal("0"))
    mgr.update_balance("bybit", "USDC", Decimal("500_000"), Decimal("500_000"), Decimal("0"))

    signals = mgr.check_rebalance("USDC")
    assert len(signals) > 0
    # Should suggest moving from binance to others
    assert any(s.from_exchange == "binance" for s in signals)


def test_no_signal_when_balanced():
    mgr = ExchangeInventoryManager(rebalance_threshold_pct=Decimal("30"))
    mgr.update_balance("binance", "BTC", Decimal("100"), Decimal("100"), Decimal("0"))
    mgr.update_balance("kraken", "BTC", Decimal("100"), Decimal("100"), Decimal("0"))

    signals = mgr.check_rebalance("BTC")
    assert len(signals) == 0


def test_inventory_snapshot():
    mgr = ExchangeInventoryManager()
    mgr.update_balance("binance", "KUSDv2", Decimal("5_000_000"), Decimal("4_000_000"), Decimal("1_000_000"))
    mgr.update_balance("binance", "BTC", Decimal("100"), Decimal("80"), Decimal("20"))

    snapshot = mgr.get_inventory_snapshot()
    assert "binance" in snapshot["exchanges"]
    assert "KUSDv2" in snapshot["exchanges"]["binance"]
    assert "KUSDv2" in snapshot["totals"]
