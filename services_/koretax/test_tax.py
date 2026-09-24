"""Tests for the KoreTax calculation engine — exact, deterministic tax math."""

from __future__ import annotations

import pytest
from money import Money
from tax import (
    TaxError,
    compound_tax,
    reverse_charge,
    tax_from_gross,
    tax_on_net,
    withholding,
)


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- tax_on_net


def test_tax_on_net_standard_vat():
    assert tax_on_net(usd("100.00"), "0.20") == usd("20.00")


def test_tax_on_net_rounds_half_up():
    # 10.05 * 0.07 = 0.7035 -> 0.70
    assert tax_on_net(usd("10.05"), "0.07") == usd("0.70")


def test_tax_on_net_negative_base_raises():
    with pytest.raises(TaxError):
        tax_on_net(usd("-1.00"), "0.2")


def test_tax_on_net_negative_rate_raises():
    with pytest.raises(TaxError):
        tax_on_net(usd("100.00"), "-0.2")


# --------------------------------------------------------------------- tax_from_gross


def test_tax_from_gross_extracts_and_sums():
    r = tax_from_gross(usd("120.00"), "0.20")
    # net = 120/1.2 = 100.00, tax = 20.00
    assert r["net"] == {"amount": "100.00", "currency": "USD"}
    assert r["tax"] == {"amount": "20.00", "currency": "USD"}


def test_tax_from_gross_net_plus_tax_equals_gross():
    r = tax_from_gross(usd("99.99"), "0.15")
    net = Money.from_dict(r["net"])
    tax = Money.from_dict(r["tax"])
    assert net.add(tax) == usd("99.99")


def test_tax_from_gross_zero_rate():
    r = tax_from_gross(usd("100.00"), "0")
    assert r["net"] == {"amount": "100.00", "currency": "USD"}
    assert r["tax"] == {"amount": "0.00", "currency": "USD"}


# --------------------------------------------------------------------- withholding


def test_withholding_split():
    r = withholding(usd("1000.00"), "0.15")
    assert r["withheld"] == {"amount": "150.00", "currency": "USD"}
    assert r["payable"] == {"amount": "850.00", "currency": "USD"}


def test_withholding_sums_to_gross():
    r = withholding(usd("777.77"), "0.11")
    w = Money.from_dict(r["withheld"])
    p = Money.from_dict(r["payable"])
    assert w.add(p) == usd("777.77")


def test_withholding_rate_above_one_raises():
    with pytest.raises(TaxError):
        withholding(usd("100.00"), "1.5")


# --------------------------------------------------------------------- compound_tax


def test_compound_tax_sequential():
    # base 100, [0.10, 0.05] -> +10 (=110) then +5.50 (=115.50)
    r = compound_tax(usd("100.00"), ["0.10", "0.05"])
    assert r["taxes"][0]["tax"] == {"amount": "10.00", "currency": "USD"}
    assert r["taxes"][1]["tax"] == {"amount": "5.50", "currency": "USD"}
    assert r["totalTax"] == {"amount": "15.50", "currency": "USD"}
    assert r["total"] == {"amount": "115.50", "currency": "USD"}


def test_compound_single_rate():
    r = compound_tax(usd("200.00"), ["0.20"])
    assert r["total"] == {"amount": "240.00", "currency": "USD"}


def test_compound_requires_rates():
    with pytest.raises(TaxError):
        compound_tax(usd("100.00"), [])


# --------------------------------------------------------------------- reverse_charge


def test_reverse_charge_net_zero():
    r = reverse_charge(usd("100.00"), "0.20")
    assert r["outputTax"] == {"amount": "20.00", "currency": "USD"}
    assert r["inputTax"] == {"amount": "20.00", "currency": "USD"}
    assert r["netCashEffect"] == {"amount": "0.00", "currency": "USD"}


def test_float_rate_rejected():
    with pytest.raises(TaxError):
        tax_on_net(usd("100.00"), 0.2)  # type: ignore[arg-type]
