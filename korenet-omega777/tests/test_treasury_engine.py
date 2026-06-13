"""Tests for Treasury Engine portfolio rebalancing."""

from decimal import Decimal

from services.treasury_engine import TreasuryEngine


def test_portfolio_weights():
    engine = TreasuryEngine()
    engine.update_position("fiat", Decimal("40_000_000"))
    engine.update_position("btc", Decimal("30_000_000"))
    engine.update_position("gold", Decimal("15_000_000"))
    engine.update_position("bonds", Decimal("15_000_000"))

    portfolio = engine.get_portfolio()
    assert portfolio["total_value_usd"] == "100000000"
    # Weights should match targets (40/30/15/15)
    assert portfolio["positions"]["fiat"]["actual_weight"] == "0.4"
    assert portfolio["positions"]["btc"]["actual_weight"] == "0.3"


def test_rebalance_triggered_on_drift():
    engine = TreasuryEngine()
    # Set positions with fiat heavily overweight
    engine.update_position("fiat", Decimal("70_000_000"))  # 70% vs 40% target
    engine.update_position("btc", Decimal("15_000_000"))   # 15% vs 30% target
    engine.update_position("gold", Decimal("10_000_000"))
    engine.update_position("bonds", Decimal("5_000_000"))

    orders = engine.check_rebalance_needed()
    assert len(orders) > 0
    # Fiat should be sell (overweight), BTC should be buy (underweight)
    fiat_order = next((o for o in orders if o.asset == "fiat"), None)
    btc_order = next((o for o in orders if o.asset == "btc"), None)
    assert fiat_order is not None and fiat_order.action == "sell"
    assert btc_order is not None and btc_order.action == "buy"


def test_no_rebalance_when_balanced():
    engine = TreasuryEngine()
    engine.update_position("fiat", Decimal("40_000_000"))
    engine.update_position("btc", Decimal("30_000_000"))
    engine.update_position("gold", Decimal("15_000_000"))
    engine.update_position("bonds", Decimal("15_000_000"))

    orders = engine.check_rebalance_needed()
    assert len(orders) == 0
