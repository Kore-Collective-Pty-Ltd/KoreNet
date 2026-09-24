"""Tests for the KorePricing valuation engine — exact, deterministic math."""

from __future__ import annotations

from decimal import Decimal

import pytest
from money import Money
from pricing import (
    PricingError,
    accrued_interest,
    mark_to_market,
    present_value,
    price_bond,
    unrealized_pnl,
)


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- present_value


def test_present_value_single_flow():
    # 105 one period out at 5% -> exactly 100.00
    pv = present_value([(1, "105")], "0.05", "USD")
    assert pv == usd("100.00")


def test_present_value_zero_rate_is_sum():
    pv = present_value([(1, "100"), (2, "50")], "0", "USD")
    assert pv == usd("150.00")


def test_present_value_multi_flow_positive():
    pv = present_value([(1, "50"), (2, "1050")], "0.05", "USD")
    # 50/1.05 + 1050/1.1025 = 47.6190.. + 952.3809.. = 1000.00
    assert pv == usd("1000.00")


def test_present_value_rate_too_low_raises():
    with pytest.raises(PricingError):
        present_value([(1, "100")], "-1", "USD")


def test_present_value_negative_period_raises():
    with pytest.raises(PricingError):
        present_value([(-1, "100")], "0.05", "USD")


def test_present_value_float_amount_raises():
    with pytest.raises(PricingError):
        present_value([(1, 100.5)], "0.05", "USD")  # type: ignore[list-item]


# --------------------------------------------------------------------- price_bond


def test_par_bond_prices_at_100():
    # coupon == ytm -> price is par
    assert price_bond("1000", "0.05", "0.05", 10, 1) == Decimal("100.000000")


def test_par_bond_semiannual_prices_at_100():
    assert price_bond("1000", "0.06", "0.06", 20, 2) == Decimal("100.000000")


def test_discount_bond_below_par():
    # ytm above coupon -> price below par
    assert price_bond("1000", "0.05", "0.06", 10, 1) < Decimal("100")


def test_premium_bond_above_par():
    # ytm below coupon -> price above par
    assert price_bond("1000", "0.05", "0.04", 10, 1) > Decimal("100")


def test_price_monotonic_in_yield():
    hi_y = price_bond("1000", "0.05", "0.07", 10, 1)
    lo_y = price_bond("1000", "0.05", "0.03", 10, 1)
    assert lo_y > hi_y


def test_price_bond_bad_periods_raises():
    with pytest.raises(PricingError):
        price_bond("1000", "0.05", "0.05", 0, 1)


def test_price_bond_negative_face_raises():
    with pytest.raises(PricingError):
        price_bond("-1000", "0.05", "0.05", 10, 1)


# --------------------------------------------------------------------- accrued_interest


def test_accrued_interest_half_period():
    # face 1000, 5% annual, 182/365 accrued
    ai = accrued_interest("1000", "0.05", 182, 365, 1, "USD")
    assert ai == usd("24.93")  # 50 * 182/365 = 24.9315.. -> 24.93


def test_accrued_interest_full_period_is_coupon():
    ai = accrued_interest("1000", "0.05", 365, 365, 1, "USD")
    assert ai == usd("50.00")


def test_accrued_days_exceed_period_raises():
    with pytest.raises(PricingError):
        accrued_interest("1000", "0.05", 400, 365, 1, "USD")


def test_accrued_interest_zero_days():
    ai = accrued_interest("1000", "0.05", 0, 365, 1, "USD")
    assert ai == usd("0.00")


# --------------------------------------------------------------------- mark_to_market / pnl


def test_mark_to_market():
    assert mark_to_market("10", usd("100.50")) == usd("1005.00")


def test_mark_to_market_fractional_quantity():
    assert mark_to_market("2.5", usd("100.00")) == usd("250.00")


def test_mark_to_market_negative_quantity_raises():
    with pytest.raises(PricingError):
        mark_to_market("-1", usd("100.00"))


def test_unrealized_pnl_gain():
    assert unrealized_pnl(usd("1000.00"), usd("1005.00")) == usd("5.00")


def test_unrealized_pnl_loss():
    assert unrealized_pnl(usd("1000.00"), usd("990.00")) == usd("-10.00")


def test_unrealized_pnl_currency_mismatch_raises():
    with pytest.raises(PricingError):
        unrealized_pnl(usd("1000.00"), Money.of("1000.00", "EUR"))
