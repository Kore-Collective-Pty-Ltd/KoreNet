"""Tests for the KoreBilling calculation engine — exact, deterministic math."""

from __future__ import annotations

import pytest
from billing import (
    BillingError,
    apply_discount,
    line_total,
    prorate,
    sum_money,
    tax_amount,
)
from money import Money


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- line_total


def test_line_total():
    assert line_total(usd("9.99"), "3") == usd("29.97")


def test_line_total_fractional_quantity_rounds_half_up():
    # 10.00 * 1.005 = 10.05
    assert line_total(usd("10.00"), "1.005") == usd("10.05")


def test_line_total_zero_quantity():
    assert line_total(usd("10.00"), "0") == usd("0.00")


def test_line_total_negative_quantity_raises():
    with pytest.raises(BillingError):
        line_total(usd("10.00"), "-1")


# --------------------------------------------------------------------- apply_discount


def test_apply_discount_10pct():
    assert apply_discount(usd("100.00"), "0.10") == usd("90.00")


def test_apply_discount_zero():
    assert apply_discount(usd("100.00"), "0") == usd("100.00")


def test_apply_discount_full():
    assert apply_discount(usd("100.00"), "1") == usd("0.00")


def test_apply_discount_out_of_range_raises():
    with pytest.raises(BillingError):
        apply_discount(usd("100.00"), "1.5")
    with pytest.raises(BillingError):
        apply_discount(usd("100.00"), "-0.1")


# --------------------------------------------------------------------- tax_amount


def test_tax_amount_standard_vat():
    # 20% VAT on 100 -> 20.00
    assert tax_amount(usd("100.00"), "0.20") == usd("20.00")


def test_tax_amount_rounds_half_up():
    # 7% on 10.05 = 0.7035 -> 0.70
    assert tax_amount(usd("10.05"), "0.07") == usd("0.70")


def test_tax_amount_negative_base_raises():
    with pytest.raises(BillingError):
        tax_amount(usd("-1.00"), "0.2")


def test_tax_amount_negative_rate_raises():
    with pytest.raises(BillingError):
        tax_amount(usd("100.00"), "-0.2")


# --------------------------------------------------------------------- prorate


def test_prorate_half_month():
    # 30.00 over 15/30 days -> 15.00
    assert prorate(usd("30.00"), 15, 30) == usd("15.00")


def test_prorate_full_period():
    assert prorate(usd("30.00"), 30, 30) == usd("30.00")


def test_prorate_rounds_half_up():
    # 100.00 * 1/3 = 33.333.. -> 33.33
    assert prorate(usd("100.00"), 1, 3) == usd("33.33")


def test_prorate_days_exceed_period_raises():
    with pytest.raises(BillingError):
        prorate(usd("30.00"), 40, 30)


def test_prorate_zero_period_raises():
    with pytest.raises(BillingError):
        prorate(usd("30.00"), 0, 0)


# --------------------------------------------------------------------- sum_money


def test_sum_money():
    assert sum_money([usd("10.00"), usd("20.50"), usd("0.50")], "USD") == usd("31.00")


def test_sum_money_empty_is_zero():
    assert sum_money([], "USD") == usd("0.00")


def test_sum_money_currency_mismatch_raises():
    with pytest.raises(Exception):
        sum_money([usd("10.00"), Money.of("5.00", "EUR")], "USD")


def test_float_amount_rejected():
    with pytest.raises(BillingError):
        tax_amount(usd("100.00"), 0.2)  # type: ignore[arg-type]
