"""Tests for the KoreFees calculation engine — exact, deterministic fee math."""

from __future__ import annotations

import pytest
from fees import FeeError, flat_fee, percentage_fee, tiered_fee
from money import Money


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- flat_fee


def test_flat_fee():
    assert flat_fee(usd("5.00")) == usd("5.00")


def test_flat_fee_negative_raises():
    with pytest.raises(FeeError):
        flat_fee(usd("-1.00"))


# --------------------------------------------------------------------- percentage_fee


def test_percentage_fee_basic():
    assert percentage_fee(usd("1000.00"), "0.015") == usd("15.00")


def test_percentage_fee_min_cap():
    # 1000 * 0.005 = 5, floored to minimum 20
    assert percentage_fee(usd("1000.00"), "0.005", minimum=usd("20.00")) == usd("20.00")


def test_percentage_fee_max_cap():
    # 1000 * 0.05 = 50, capped to maximum 10
    assert percentage_fee(usd("1000.00"), "0.05", maximum=usd("10.00")) == usd("10.00")


def test_percentage_fee_rounds_half_up():
    # 10.05 * 0.07 = 0.7035 -> 0.70
    assert percentage_fee(usd("10.05"), "0.07") == usd("0.70")


def test_percentage_fee_min_exceeds_max_raises():
    with pytest.raises(FeeError):
        percentage_fee(usd("100.00"), "0.1", minimum=usd("50.00"), maximum=usd("10.00"))


def test_percentage_fee_negative_rate_raises():
    with pytest.raises(FeeError):
        percentage_fee(usd("100.00"), "-0.1")


def test_percentage_fee_cap_currency_mismatch_raises():
    with pytest.raises(FeeError):
        percentage_fee(usd("100.00"), "0.1", minimum=Money.of("1.00", "EUR"))


# --------------------------------------------------------------------- tiered_fee


TIERS = [("1000", "0.02"), ("5000", "0.01"), (None, "0.005")]


def test_tiered_single_band():
    # 500 fully in first band: 500 * 0.02 = 10.00
    assert tiered_fee(usd("500.00"), TIERS) == usd("10.00")


def test_tiered_two_bands():
    # 1000*0.02 + 2000*0.01 = 20 + 20 = 40.00
    assert tiered_fee(usd("3000.00"), TIERS) == usd("40.00")


def test_tiered_all_bands():
    # 1000*0.02 + 4000*0.01 + 5000*0.005 = 20 + 40 + 25 = 85.00
    assert tiered_fee(usd("10000.00"), TIERS) == usd("85.00")


def test_tiered_exact_boundary():
    # exactly 1000 -> only first band: 20.00
    assert tiered_fee(usd("1000.00"), TIERS) == usd("20.00")


def test_tiered_zero_base():
    assert tiered_fee(usd("0.00"), TIERS) == usd("0.00")


def test_tiered_requires_tiers():
    with pytest.raises(FeeError):
        tiered_fee(usd("100.00"), [])


def test_tiered_non_ascending_raises():
    with pytest.raises(FeeError):
        tiered_fee(usd("100.00"), [("5000", "0.01"), ("1000", "0.02"), (None, "0.005")])


def test_tiered_open_ended_must_be_last():
    with pytest.raises(FeeError):
        tiered_fee(usd("100.00"), [(None, "0.02"), ("1000", "0.01")])


def test_tiered_must_cover_base():
    # bounded tiers that don't reach the base -> fail closed
    with pytest.raises(FeeError):
        tiered_fee(usd("2000.00"), [("1000", "0.02")])


def test_float_rate_rejected():
    with pytest.raises(FeeError):
        percentage_fee(usd("100.00"), 0.1)  # type: ignore[arg-type]
