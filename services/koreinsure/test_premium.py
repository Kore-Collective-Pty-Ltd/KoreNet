"""KoreInsure premium & reserve engine — unit tests (no stubs; real actuarial math)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from money import Money
from premium import (
    PremiumError,
    compute_premium,
    earned_premium,
    loss_ratio,
    parse_factor,
    parse_rate,
    unearned_premium,
)

# --------------------------------------------------------------- parsing


def test_parse_rate_ok_and_bounds():
    assert parse_rate("0.015") == Decimal("0.015")
    assert parse_rate("1") == Decimal("1")
    for bad in (1.5, "0", "-0.1", "1.01"):
        with pytest.raises(PremiumError):
            parse_rate(bad)


def test_parse_factor():
    assert parse_factor("1.25") == Decimal("1.25")
    for bad in (2.0, "0", "-1"):
        with pytest.raises(PremiumError):
            parse_factor(bad)


# --------------------------------------------------------------- premium


def test_compute_premium_basic():
    # 1,000,000 @ 1.5% = 15,000
    p = compute_premium(sum_insured=Money.of("1000000.00", "USD"), base_rate="0.015")
    assert p == Money.of("15000.00", "USD")


def test_compute_premium_with_factors():
    # 1,000,000 * 0.015 * 1.2 * 0.9 = 16,200
    p = compute_premium(
        sum_insured=Money.of("1000000.00", "USD"),
        base_rate="0.015",
        factors=["1.2", "0.9"],
    )
    assert p == Money.of("16200.00", "USD")


def test_compute_premium_minimum_floor():
    p = compute_premium(
        sum_insured=Money.of("1000.00", "USD"),
        base_rate="0.001",
        minimum_premium=Money.of("500.00", "USD"),
    )
    # 1000 * 0.001 = 1.00 -> floored to 500.00
    assert p == Money.of("500.00", "USD")


def test_compute_premium_rounds_half_up():
    # 12345.67 * 0.015 = 185.18505 -> 185.19
    p = compute_premium(sum_insured=Money.of("12345.67", "USD"), base_rate="0.015")
    assert p == Money.of("185.19", "USD")


def test_compute_premium_rejects_nonpositive_sum():
    with pytest.raises(PremiumError):
        compute_premium(sum_insured=Money.zero("USD"), base_rate="0.015")


# --------------------------------------------------------------- reserves

EFF = date(2026, 1, 1)
EXP = date(2027, 1, 1)  # 365-day policy


def test_unearned_premium_half_year():
    # as_of mid-term: 2026-07-02 leaves 183 days of 365
    upr = unearned_premium(
        premium=Money.of("36500.00", "USD"),
        effective=EFF,
        expiry=EXP,
        as_of=date(2026, 7, 2),
    )
    # 36500 * 183/365 = 18300.00
    assert upr == Money.of("18300.00", "USD")


def test_unearned_before_start_is_full():
    upr = unearned_premium(
        premium=Money.of("100.00", "USD"),
        effective=EFF,
        expiry=EXP,
        as_of=date(2025, 12, 1),
    )
    assert upr == Money.of("100.00", "USD")


def test_unearned_after_expiry_is_zero():
    upr = unearned_premium(
        premium=Money.of("100.00", "USD"),
        effective=EFF,
        expiry=EXP,
        as_of=date(2027, 6, 1),
    )
    assert upr == Money.zero("USD")


def test_earned_plus_unearned_equals_premium():
    prem = Money.of("36500.00", "USD")
    as_of = date(2026, 7, 2)
    upr = unearned_premium(premium=prem, effective=EFF, expiry=EXP, as_of=as_of)
    earned = earned_premium(premium=prem, effective=EFF, expiry=EXP, as_of=as_of)
    assert (earned + upr) == prem


def test_unearned_rejects_bad_span():
    with pytest.raises(PremiumError):
        unearned_premium(
            premium=Money.of("1.00", "USD"), effective=EXP, expiry=EFF, as_of=EFF
        )


# --------------------------------------------------------------- loss ratio


def test_loss_ratio():
    lr = loss_ratio(Money.of("60000.00", "USD"), Money.of("100000.00", "USD"))
    assert lr == Decimal("0.600000")


def test_loss_ratio_zero_earned():
    assert loss_ratio(Money.of("1.00", "USD"), Money.zero("USD")) == Decimal(0)
