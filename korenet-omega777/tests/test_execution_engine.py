"""Tests for Execution Engine."""

import asyncio
from decimal import Decimal

import pytest

from services.execution_engine import ExecutionEngine, ExecutionOrder, OrderStatus


def test_valid_order_passes_validation():
    engine = ExecutionEngine(max_order_size_usd=Decimal("10_000_000"))
    order = ExecutionOrder(exchange="binance", symbol="KUSDv2/USDC", side="buy", qty=Decimal("1_000_000"))
    assert engine.validate_order(order) is None


def test_oversized_order_rejected():
    engine = ExecutionEngine(max_order_size_usd=Decimal("1_000_000"))
    order = ExecutionOrder(
        exchange="binance", symbol="KUSDv2/USDC", side="buy",
        qty=Decimal("5_000_000"), limit_price=Decimal("1.0")
    )
    error = engine.validate_order(order)
    assert error is not None and "max size" in error


def test_halted_engine_rejects_all():
    engine = ExecutionEngine()
    engine.halt("test halt")
    order = ExecutionOrder(exchange="binance", symbol="KUSDv2/USDC", side="buy", qty=Decimal("100"))
    error = engine.validate_order(order)
    assert error == "execution engine halted"


def test_execute_records_stats():
    engine = ExecutionEngine()
    order = ExecutionOrder(exchange="kraken", symbol="KUSDv2/BTC", side="sell", qty=Decimal("500_000"))

    result = asyncio.run(engine.execute(order))
    assert result.success
    stats = engine.get_stats()
    assert stats["total_executions"] == 1
    assert stats["successful"] == 1


def test_resume_after_halt():
    engine = ExecutionEngine()
    engine.halt("test")
    assert engine.is_halted
    engine.resume()
    assert not engine.is_halted
