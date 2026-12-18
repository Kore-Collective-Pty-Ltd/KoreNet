"""Tests for the KoreLimit exposure engine — exact, deterministic limit math."""

from __future__ import annotations

from decimal import Decimal

import pytest
from limits import (
    APPROVE,
    APPROVE_WITH_WARNING,
    DECLINE,
    HARD_BREACH,
    OK,
    SOFT_BREACH,
    LimitError,
    available,
    classify_exposure,
    evaluate_drawdown,
    soft_amount,
    utilization_pct,
)
from money import Money


def usd(x: str) -> Money:
    return Money.of(x, "USD")


def pct(x: str) -> Decimal:
    return Decimal(x)


# --------------------------------------------------------------------- soft_amount


def test_soft_amount():
    assert soft_amount(usd("1000.00"), pct("80")) == usd("800.00")


def test_soft_amount_bad_pct_raises():
    with pytest.raises(LimitError):
        soft_amount(usd("1000.00"), pct("150"))


# --------------------------------------------------------------------- utilization_pct


def test_utilization_pct():
    assert utilization_pct(usd("500.00"), usd("1000.00")) == Decimal("50.0000")


def test_utilization_pct_over_100():
    assert utilization_pct(usd("1200.00"), usd("1000.00")) == Decimal("120.0000")


def test_utilization_zero_limit_raises():
    with pytest.raises(LimitError):
        utilization_pct(usd("1.00"), usd("0.00"))


# --------------------------------------------------------------------- available


def test_available_headroom():
    assert available(usd("1000.00"), usd("300.00")) == usd("700.00")


def test_available_negative_when_over():
    assert available(usd("1000.00"), usd("1200.00")) == usd("-200.00")


# --------------------------------------------------------------------- classify_exposure


def test_classify_ok():
    assert classify_exposure(usd("500.00"), usd("1000.00"), pct("80")) == OK


def test_classify_soft_breach():
    assert classify_exposure(usd("800.00"), usd("1000.00"), pct("80")) == SOFT_BREACH


def test_classify_hard_breach():
    assert classify_exposure(usd("1100.00"), usd("1000.00"), pct("80")) == HARD_BREACH


def test_classify_at_cap_is_soft():
    # exactly at cap -> not over, but at/above soft -> SOFT_BREACH
    assert classify_exposure(usd("1000.00"), usd("1000.00"), pct("80")) == SOFT_BREACH


# --------------------------------------------------------------------- evaluate_drawdown


def test_drawdown_approve():
    r = evaluate_drawdown(usd("100.00"), usd("200.00"), usd("1000.00"), pct("80"), True)
    assert r["decision"] == APPROVE
    assert r["status"] == OK
    assert r["projectedUsed"] == {"amount": "300.00", "currency": "USD"}


def test_drawdown_warns_on_soft():
    r = evaluate_drawdown(usd("700.00"), usd("100.00"), usd("1000.00"), pct("80"), True)
    assert r["decision"] == APPROVE_WITH_WARNING
    assert r["status"] == SOFT_BREACH


def test_drawdown_declines_hard_when_enforced():
    r = evaluate_drawdown(usd("900.00"), usd("200.00"), usd("1000.00"), pct("80"), True)
    assert r["decision"] == DECLINE
    assert r["status"] == HARD_BREACH


def test_drawdown_warns_hard_when_not_enforced():
    r = evaluate_drawdown(
        usd("900.00"), usd("200.00"), usd("1000.00"), pct("80"), False
    )
    assert r["decision"] == APPROVE_WITH_WARNING
    assert r["status"] == HARD_BREACH


def test_drawdown_negative_requested_raises():
    with pytest.raises(LimitError):
        evaluate_drawdown(usd("0.00"), usd("-1.00"), usd("1000.00"), pct("80"), True)


def test_drawdown_currency_mismatch_raises():
    with pytest.raises(LimitError):
        evaluate_drawdown(
            usd("0.00"), Money.of("1.00", "EUR"), usd("1000.00"), pct("80"), True
        )
