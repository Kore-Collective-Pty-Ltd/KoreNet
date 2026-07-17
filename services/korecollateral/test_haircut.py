"""KoreCollateral haircut & margin engine — unit tests (no stubs; real CSA math)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from haircut import (
    HaircutError,
    apply_haircut,
    coverage_ratio,
    margin_status,
    parse_haircut,
)
from money import Money

# --------------------------------------------------------------- haircut


def test_parse_haircut_ok():
    assert parse_haircut("0.02") == Decimal("0.02")
    assert parse_haircut(0) == Decimal("0")


@pytest.mark.parametrize("bad", [1.5, "-0.1", "1", "1.2", "abc"])
def test_parse_haircut_rejections(bad):
    with pytest.raises(HaircutError):
        parse_haircut(bad)


def test_apply_haircut_value():
    # 1,000,000 govt bond @ 2% haircut -> 980,000
    cv = apply_haircut(Money.of("1000000.00", "USD"), "0.02")
    assert cv == Money.of("980000.00", "USD")


def test_apply_haircut_rounds_down():
    # 100.00 * (1 - 0.015) = 98.5 exactly -> 98.50; test a rounding-down case
    cv = apply_haircut(Money.of("100.00", "USD"), "0.015")
    assert cv == Money.of("98.50", "USD")
    # 33.33 * (1 - 0.10) = 29.997 -> round DOWN to 29.99
    cv2 = apply_haircut(Money.of("33.33", "USD"), "0.10")
    assert cv2 == Money.of("29.99", "USD")


def test_apply_haircut_zero_haircut_is_identity():
    assert apply_haircut(Money.of("500.00", "EUR"), "0") == Money.of("500.00", "EUR")


def test_apply_haircut_rejects_negative_value():
    with pytest.raises(HaircutError):
        apply_haircut(Money.of("-1.00", "USD"), "0.02")


# --------------------------------------------------------------- margin status


def test_margin_call_required():
    # exposure 1,000,000; threshold 100,000; posted 500,000; mta 50,000
    # credit support = 900,000; shortfall = 400,000 >= mta -> call 400,000
    st = margin_status(
        exposure=Money.of("1000000.00", "USD"),
        posted_collateral=Money.of("500000.00", "USD"),
        threshold=Money.of("100000.00", "USD"),
        mta=Money.of("50000.00", "USD"),
    )
    assert st["callRequired"] is True
    assert st["callAmount"] == {"amount": "400000.00", "currency": "USD"}
    assert st["creditSupportAmount"] == {"amount": "900000.00", "currency": "USD"}
    assert st["covered"] is False


def test_margin_covered_no_call():
    st = margin_status(
        exposure=Money.of("500000.00", "USD"),
        posted_collateral=Money.of("500000.00", "USD"),
        threshold=Money.of("100000.00", "USD"),
        mta=Money.of("50000.00", "USD"),
    )
    assert st["callRequired"] is False
    assert st["covered"] is True
    assert st["callAmount"] == {"amount": "0.00", "currency": "USD"}


def test_margin_shortfall_below_mta_no_call():
    # credit support 400,000; posted 390,000; shortfall 10,000 < mta 50,000 -> no call
    st = margin_status(
        exposure=Money.of("500000.00", "USD"),
        posted_collateral=Money.of("390000.00", "USD"),
        threshold=Money.of("100000.00", "USD"),
        mta=Money.of("50000.00", "USD"),
    )
    assert st["callRequired"] is False
    assert st["shortfall"] == {"amount": "10000.00", "currency": "USD"}
    assert st["callAmount"] == {"amount": "0.00", "currency": "USD"}


def test_margin_exposure_below_threshold():
    st = margin_status(
        exposure=Money.of("50000.00", "USD"),
        posted_collateral=Money.zero("USD"),
        threshold=Money.of("100000.00", "USD"),
        mta=Money.of("1000.00", "USD"),
    )
    assert st["creditSupportAmount"] == {"amount": "0.00", "currency": "USD"}
    assert st["callRequired"] is False


def test_margin_currency_mismatch_raises():
    with pytest.raises(HaircutError):
        margin_status(
            exposure=Money.of("1.00", "USD"),
            posted_collateral=Money.of("1.00", "EUR"),
            threshold=Money.zero("USD"),
            mta=Money.zero("USD"),
        )


# --------------------------------------------------------------- coverage ratio


def test_coverage_ratio():
    r = coverage_ratio(Money.of("1000000.00", "USD"), Money.of("500000.00", "USD"))
    assert r == Decimal("0.500000")


def test_coverage_ratio_zero_exposure_is_one():
    assert coverage_ratio(Money.zero("USD"), Money.of("10.00", "USD")) == Decimal(1)
