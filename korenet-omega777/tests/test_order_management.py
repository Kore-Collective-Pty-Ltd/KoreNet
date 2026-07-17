"""Tests for Order Management System."""

from decimal import Decimal

import pytest

from services.order_management import OrderManagementSystem, Strategy, OrderState


def test_submit_and_confirm():
    oms = OrderManagementSystem()
    order = oms.submit("binance", "KUSDv2/USDC", "buy", Decimal("1000"), Decimal("1.01"), Strategy.ARBITRAGE)

    assert order.state == OrderState.PENDING
    oms.confirm(order.order_id, "BIN-123456")
    assert order.state == OrderState.OPEN
    assert order.exchange_order_id == "BIN-123456"


def test_partial_and_full_fill():
    oms = OrderManagementSystem()
    order = oms.submit("kraken", "KUSDv2/BTC", "sell", Decimal("5000"), Decimal("0.000016"), Strategy.LIQUIDITY)
    oms.confirm(order.order_id, "KRK-001")

    oms.fill(order.order_id, Decimal("2000"), Decimal("0.0000161"), Decimal("0.5"))
    assert order.state == OrderState.PARTIAL
    assert order.fill_pct == Decimal("40")

    oms.fill(order.order_id, Decimal("3000"), Decimal("0.0000159"), Decimal("0.7"))
    assert order.state == OrderState.FILLED
    assert order.filled_qty == Decimal("5000")


def test_pnl_calculation_sell():
    oms = OrderManagementSystem()
    # Place sell at 1.01, filled at 1.02 → profit
    order = oms.submit("binance", "KUSDv2/USDC", "sell", Decimal("10000"), Decimal("1.01"), Strategy.ARBITRAGE)
    oms.confirm(order.order_id, "X")
    oms.fill(order.order_id, Decimal("10000"), Decimal("1.02"), Decimal("10"))

    assert order.realized_pnl == Decimal("10000") * (Decimal("1.02") - Decimal("1.01")) - Decimal("10")


def test_max_open_orders_limit():
    oms = OrderManagementSystem(max_open_orders=3)
    for i in range(3):
        oms.submit("binance", "X", "buy", Decimal("100"), Decimal("1"), Strategy.ROUTING)

    with pytest.raises(ValueError, match="max open orders"):
        oms.submit("binance", "X", "buy", Decimal("100"), Decimal("1"), Strategy.ROUTING)


def test_cancel_order():
    oms = OrderManagementSystem()
    order = oms.submit("bybit", "KUSDv2/USDC", "buy", Decimal("500"), Decimal("1"), Strategy.REBALANCE)
    oms.cancel(order.order_id)
    assert order.state == OrderState.CANCELLED
    assert order.is_terminal


def test_stats_by_strategy():
    oms = OrderManagementSystem()
    o1 = oms.submit("binance", "X", "sell", Decimal("1000"), Decimal("1.01"), Strategy.ARBITRAGE)
    oms.confirm(o1.order_id, "A")
    oms.fill(o1.order_id, Decimal("1000"), Decimal("1.02"), Decimal("1"))

    o2 = oms.submit("kraken", "X", "buy", Decimal("500"), Decimal("1.00"), Strategy.LIQUIDITY)
    oms.confirm(o2.order_id, "B")
    oms.fill(o2.order_id, Decimal("500"), Decimal("0.99"), Decimal("0.5"))

    stats = oms.get_stats()
    assert stats["filled_orders"] == 2
    assert "arbitrage" in stats["pnl_by_strategy"]
