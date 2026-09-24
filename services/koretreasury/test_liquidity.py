"""Tests for the KoreTreasury liquidity engine — exact math, fail-closed."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from liquidity import (
    LiquidityError,
    assess_buffer,
    bucket_forecast,
    coverage_ratio,
    net_position,
)
from money import Money


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- net_position


def test_net_position_exact():
    pos = net_position([usd("100.50"), usd("25.25")], [usd("40.00")], "USD")
    assert pos == usd("85.75")


def test_net_position_can_go_negative():
    pos = net_position([usd("10.00")], [usd("30.00")], "USD")
    assert pos.is_negative
    assert pos == usd("-20.00")


def test_net_position_currency_mismatch_raises():
    with pytest.raises(LiquidityError):
        net_position([Money.of("1.00", "EUR")], [], "USD")


def test_net_position_empty_is_zero():
    assert net_position([], [], "USD") == Money.zero("USD")


# --------------------------------------------------------------------- assess_buffer


def test_assess_buffer_breach():
    r = assess_buffer(usd("50.00"), usd("200.00"), usd("100.00"))
    assert r["status"] == "BREACH"
    assert r["deficit"] == usd("150.00")  # target - available
    assert r["sweepable"] == usd("0.00")


def test_assess_buffer_below_target():
    r = assess_buffer(usd("150.00"), usd("200.00"), usd("100.00"))
    assert r["status"] == "BELOW_TARGET"
    assert r["topUp"] == usd("50.00")


def test_assess_buffer_at_target():
    r = assess_buffer(usd("200.00"), usd("200.00"), usd("100.00"))
    assert r["status"] == "AT_TARGET"
    assert r["sweepable"] == usd("0.00")


def test_assess_buffer_surplus():
    r = assess_buffer(usd("350.00"), usd("200.00"), usd("100.00"))
    assert r["status"] == "SURPLUS"
    assert r["sweepable"] == usd("150.00")


def test_assess_buffer_minimum_exceeds_target_raises():
    with pytest.raises(LiquidityError):
        assess_buffer(usd("100.00"), usd("100.00"), usd("200.00"))


def test_assess_buffer_negative_buffer_raises():
    with pytest.raises(LiquidityError):
        assess_buffer(usd("100.00"), usd("-1.00"), usd("0.00"))


def test_assess_buffer_currency_mismatch_raises():
    with pytest.raises(LiquidityError):
        assess_buffer(usd("100.00"), Money.of("100.00", "EUR"), usd("0.00"))


# --------------------------------------------------------------------- coverage_ratio


def test_coverage_ratio_exact():
    r = coverage_ratio(usd("150.00"), usd("100.00"))
    assert r == Decimal("1.500000")


def test_coverage_ratio_below_one():
    r = coverage_ratio(usd("50.00"), usd("200.00"))
    assert r == Decimal("0.250000")


def test_coverage_ratio_required_zero_raises():
    with pytest.raises(LiquidityError):
        coverage_ratio(usd("50.00"), usd("0.00"))


def test_coverage_ratio_currency_mismatch_raises():
    with pytest.raises(LiquidityError):
        coverage_ratio(usd("50.00"), Money.of("10.00", "EUR"))


# --------------------------------------------------------------------- bucket_forecast


def test_bucket_forecast_running_balance():
    flows = [
        (date(2026, 1, 5), usd("100.00")),
        (date(2026, 1, 20), usd("-40.00")),
        (date(2026, 2, 10), usd("25.00")),
    ]
    edges = [date(2026, 1, 15), date(2026, 1, 31)]
    out = bucket_forecast(usd("10.00"), flows, edges)
    assert [b["bucket"] for b in out] == [
        "<= 2026-01-15",
        "<= 2026-01-31",
        "later",
    ]
    # bucket 1: +100 -> closing 110
    assert out[0]["closing"] == {"amount": "110.00", "currency": "USD"}
    # bucket 2: -40 -> closing 70
    assert out[1]["closing"] == {"amount": "70.00", "currency": "USD"}
    # later: +25 -> closing 95
    assert out[2]["closing"] == {"amount": "95.00", "currency": "USD"}


def test_bucket_forecast_non_ascending_edges_raises():
    with pytest.raises(LiquidityError):
        bucket_forecast(usd("0.00"), [], [date(2026, 2, 1), date(2026, 1, 1)])


def test_bucket_forecast_currency_mismatch_raises():
    with pytest.raises(LiquidityError):
        bucket_forecast(
            usd("0.00"),
            [(date(2026, 1, 1), Money.of("1.00", "EUR"))],
            [date(2026, 6, 30)],
        )
