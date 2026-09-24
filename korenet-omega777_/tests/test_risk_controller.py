"""Tests for Omega777 Risk Controller."""

from decimal import Decimal

from services.risk_controller import RiskController, RiskLevel


def test_pre_trade_passes_valid_order():
    rc = RiskController()
    checks = rc.check_pre_trade(
        order_size_usd=Decimal("1_000_000"),
        available_balance_usd=Decimal("5_000_000"),
        estimated_slippage_bps=20,
    )
    assert all(c.passed for c in checks)


def test_pre_trade_fails_insufficient_balance():
    rc = RiskController()
    checks = rc.check_pre_trade(
        order_size_usd=Decimal("10_000_000"),
        available_balance_usd=Decimal("1_000_000"),
        estimated_slippage_bps=10,
    )
    balance_check = next(c for c in checks if c.name == "balance")
    assert not balance_check.passed


def test_pre_trade_fails_excessive_slippage():
    rc = RiskController(max_slippage_bps=30)
    checks = rc.check_pre_trade(
        order_size_usd=Decimal("100"),
        available_balance_usd=Decimal("1000"),
        estimated_slippage_bps=50,
    )
    slippage_check = next(c for c in checks if c.name == "slippage")
    assert not slippage_check.passed


def test_system_halts_on_reserve_breach():
    rc = RiskController(min_reserve_ratio=Decimal("1.0"))
    checks = rc.check_system_health(
        reserve_ratio=Decimal("0.8"),
        total_liquidity_depth_usd=Decimal("1_000_000"),
        nav_calculated=Decimal("1.0"),
        nav_reported=Decimal("1.0"),
    )
    assert rc.is_halted
    assert rc.risk_level == RiskLevel.HALTED


def test_system_halts_on_nav_mismatch():
    rc = RiskController(max_nav_deviation_bps=50)
    rc.check_system_health(
        reserve_ratio=Decimal("1.5"),
        total_liquidity_depth_usd=Decimal("5_000_000"),
        nav_calculated=Decimal("1.10"),
        nav_reported=Decimal("1.00"),  # 10% mismatch = 1000bps > 50bps
    )
    assert rc.is_halted


def test_halted_system_blocks_trading():
    rc = RiskController()
    rc._trigger_halt("test")
    checks = rc.check_pre_trade(Decimal("1"), Decimal("100"), 0)
    assert not checks[0].passed
    assert checks[0].level == RiskLevel.HALTED
