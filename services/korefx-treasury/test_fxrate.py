"""KoreFX rate engine — unit tests (no stubs; real FX math)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from fxrate import (
    CurrencyPair,
    FxRateError,
    convert,
    derive_rate,
    forward_rate,
    implied_forward_points,
    invert_rate,
    parse_rate,
    pip_size,
    spot_value_date,
    tenor_value_date,
)
from money import Money

# --------------------------------------------------------------- CurrencyPair


def test_parse_compact_and_slashed():
    assert CurrencyPair.parse("EURUSD").code == "EURUSD"
    assert CurrencyPair.parse("eur/usd").slashed == "EUR/USD"
    assert CurrencyPair.parse(" GBP/JPY ").base == "GBP"


@pytest.mark.parametrize("bad", ["", "EUR", "EURUS", "EUR/USD/GBP", "EURXXX"])
def test_parse_rejects_bad(bad):
    with pytest.raises(FxRateError):
        CurrencyPair.parse(bad)


def test_degenerate_pair_rejected():
    with pytest.raises(FxRateError):
        CurrencyPair("USD", "USD")


def test_inverse():
    assert CurrencyPair.parse("EURUSD").inverse().code == "USDEUR"


# --------------------------------------------------------------- rates


def test_parse_rate_rejects_float_and_nonpositive():
    with pytest.raises(FxRateError):
        parse_rate(1.23)  # float
    with pytest.raises(FxRateError):
        parse_rate("0")
    with pytest.raises(FxRateError):
        parse_rate("-1.1")
    assert parse_rate("1.0875") == Decimal("1.0875")


def test_pip_size():
    assert pip_size(CurrencyPair.parse("EURUSD")) == Decimal("0.0001")
    assert pip_size(CurrencyPair.parse("USDJPY")) == Decimal("0.01")


def test_invert_rate_roundtrip():
    inv = invert_rate("1.25")
    assert inv == Decimal("0.8")
    # invert of invert is close to original at high precision
    assert invert_rate(inv) == Decimal("1.25")


# --------------------------------------------------------------- cross rates


def test_derive_direct_quote():
    assert derive_rate(CurrencyPair.parse("EURUSD"), {"EURUSD": "1.0875"}) == Decimal(
        "1.0875"
    )


def test_derive_inverse_quote():
    r = derive_rate(CurrencyPair.parse("USDEUR"), {"EURUSD": "1.25"})
    assert r == Decimal("0.8")


def test_derive_cross_via_common_base():
    # EUR/GBP from EUR/USD and GBP/USD  => (EUR/USD) / (GBP/USD)
    quotes = {"EURUSD": "1.20", "GBPUSD": "1.50"}
    r = derive_rate(CurrencyPair.parse("EURGBP"), quotes)
    assert r == Decimal("0.8")  # 1.20 / 1.50


def test_derive_cross_multi_hop():
    # ZAR/JPY from USDZAR, USDJPY (USD common). ZAR->USD->JPY.
    quotes = {"USDZAR": "18.00", "USDJPY": "150.00"}
    r = derive_rate(CurrencyPair.parse("ZARJPY"), quotes)
    # ZAR->USD = 1/18 ; USD->JPY = 150 ; product = 150/18, presented at 10dp
    assert r == Decimal("8.3333333333")


def test_derive_unconnected_raises():
    with pytest.raises(FxRateError):
        derive_rate(CurrencyPair.parse("EURJPY"), {"GBPUSD": "1.5"})


# --------------------------------------------------------------- forwards


def test_forward_rate_and_points_roundtrip():
    pair = CurrencyPair.parse("EURUSD")
    fwd = forward_rate("1.0875", "25", pair)  # +25 pips
    assert fwd == Decimal("1.0900")
    pts = implied_forward_points("1.0875", fwd, pair)
    assert pts == Decimal("25")


def test_forward_points_negative():
    pair = CurrencyPair.parse("USDJPY")
    fwd = forward_rate("150.00", "-50", pair)  # -50 pips at 0.01
    assert fwd == Decimal("149.50")


def test_forward_rate_nonpositive_raises():
    with pytest.raises(FxRateError):
        forward_rate("0.0001", "-10", CurrencyPair.parse("EURUSD"))


# --------------------------------------------------------------- value dates


def test_spot_value_date_skips_weekend():
    # Wednesday 2026-07-15 -> T+2 = Friday 2026-07-17
    assert spot_value_date(date(2026, 7, 15)) == date(2026, 7, 17)
    # Thursday 2026-07-16 -> T+2 rolls over weekend to Monday 2026-07-20
    assert spot_value_date(date(2026, 7, 16)) == date(2026, 7, 20)


def test_tenor_value_date_month_and_weekend_roll():
    # spot for Wed 2026-07-15 is Fri 2026-07-17; +1M = 2026-08-17 (Mon)
    assert tenor_value_date(date(2026, 7, 15), "1M") == date(2026, 8, 17)


def test_tenor_spot_equals_spot():
    assert tenor_value_date(date(2026, 7, 15), "SPOT") == spot_value_date(
        date(2026, 7, 15)
    )


def test_unknown_tenor_raises():
    with pytest.raises(FxRateError):
        tenor_value_date(date(2026, 7, 15), "13M")


# --------------------------------------------------------------- convert


def test_convert_exact_and_rounded():
    notional = Money.of("1000000.00", "EUR")
    counter = convert(notional, "1.0875", "USD")
    assert counter == Money.of("1087500.00", "USD")


def test_convert_rounds_half_up_to_minor_units():
    # 100.00 EUR * 1.23456 = 123.456 -> USD 2dp HALF_UP => 123.46
    counter = convert(Money.of("100.00", "EUR"), "1.23456", "USD")
    assert counter == Money.of("123.46", "USD")


def test_convert_jpy_zero_minor_units():
    counter = convert(Money.of("100.00", "USD"), "150.4", "JPY")
    assert counter == Money.of("15040", "JPY")


def test_convert_rejects_bad_currency():
    with pytest.raises(FxRateError):
        convert(Money.of("1.00", "USD"), "1.0", "XXX")
