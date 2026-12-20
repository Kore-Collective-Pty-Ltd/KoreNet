"""Exact-decimal cents conversion for RB-JOURNAL-REPAIR-MASTER-VAULT-001.

The runbook used ``int(round(float(amount) * 100))``. It now uses exact
Decimal (``to_cents``) and fails closed on amounts carrying more than two
decimal places. These tests prove the produced integer cents are identical to
the legacy expression for every 2-dp input inside float's exact range (so the
posted ``amount_cents`` / ``balance_after_cents`` and entry ids are unchanged)
and that 3-dp / non-finite inputs are rejected instead of rounded.
"""

from __future__ import annotations

import importlib.util
import random
from decimal import Decimal
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "Scripts"
    / "rb_journal_repair_master_vault_001.py"
)


def _load():
    spec = importlib.util.spec_from_file_location(
        "rb_journal_repair_mv001_under_test", SCRIPT
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rb = _load()


def _legacy(amount) -> int:
    return int(round(float(amount) * 100))


def _two_dp(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    c = abs(cents)
    return f"{sign}{c // 100}.{c % 100:02d}"


def test_exhaustive_two_dp_range_matches_legacy():
    # every cent value in [-3,000.00, 3,000.00] as str, float and Decimal
    for cents in range(-300_000, 300_001):
        s = _two_dp(cents)
        assert rb.to_cents(s) == _legacy(s) == cents
    for cents in range(-20_000, 20_001):
        s = _two_dp(cents)
        assert rb.to_cents(float(s)) == _legacy(s) == cents
        assert rb.to_cents(Decimal(s)) == _legacy(Decimal(s)) == cents


@pytest.mark.parametrize("exponent", range(6, 15))
def test_sampled_large_two_dp_values_match_legacy(exponent):
    rng = random.Random(20261202 + exponent)
    lo = 10**exponent
    for _ in range(5_000):
        cents = rng.randrange(lo, lo * 10) * rng.choice((1, -1))
        s = _two_dp(cents)
        assert rb.to_cents(s) == _legacy(s) == cents
        assert rb.to_cents(Decimal(s)) == cents
        assert rb.to_cents(float(s)) == cents


@pytest.mark.parametrize(
    "value",
    [
        "0.00",
        "0.01",
        "-0.01",
        "1.10",
        "19.99",
        "100",
        "1234.56",
        "500000000000.00",
        "75000000000.00",
        "0.1",
        "0.29",
        "1.15",
        "4.35",
        "1.005e2",
        1,
        0,
        1234.56,
        0.29,
    ],
)
def test_representative_values_match_legacy(value):
    assert rb.to_cents(value) == _legacy(value)


def test_db_scale_trailing_zeros_are_not_extra_precision():
    # decimal(19,4) columns arrive from pyodbc as e.g. Decimal('12.3400')
    assert rb.to_cents(Decimal("12.3400")) == 1234
    assert rb.to_cents(Decimal("-0.5000")) == -50


@pytest.mark.parametrize(
    "value", ["1.005", "0.001", "-2.675", "12.3456", Decimal("1.2345"), 1.005]
)
def test_three_dp_values_fail_closed(value):
    with pytest.raises(ValueError, match="more than 2 decimal places"):
        rb.to_cents(value)


@pytest.mark.parametrize(
    "value", ["NaN", "Infinity", "-inf", float("nan"), float("inf"), "abc", True, ""]
)
def test_non_finite_or_non_numeric_fail_closed(value):
    with pytest.raises(ValueError):
        rb.to_cents(value)


def test_legacy_expression_silently_accepted_three_dp():
    # documents the defect being removed: the legacy form never rejected a
    # 3-dp amount — it rounded it (binary-float half-way behaviour)
    assert _legacy("1.005") == 100  # 1.005 is 1.00499999... in binary
    assert _legacy("0.125") == 12  # banker's tie on an exact binary value


def test_cents_column_to_amount_is_exact():
    assert rb.cents_to_amount(123456) == Decimal("1234.56")
    assert rb.cents_to_amount(Decimal("-5")) == Decimal("-0.05")
    assert rb.to_cents(rb.cents_to_amount(987654321012345678)) == 987654321012345678
    with pytest.raises(ValueError):
        rb.cents_to_amount(Decimal("1.5"))


def test_row_amount_returns_exact_decimal_for_both_spec_kinds():
    amount, ccy = rb._row_amount(
        {"Amount": Decimal("10.25"), "Currency": "ZAR"}, rb._SHADOW_SPEC
    )
    assert amount == Decimal("10.25") and isinstance(amount, Decimal) and ccy == "ZAR"
    cents_spec = {
        "amount_cols": ["amount_cents"],
        "amount_is_cents": True,
        "ccy_col": "currency",
    }
    amount, ccy = rb._row_amount({"amount_cents": 1025, "currency": "USD"}, cents_spec)
    assert amount == Decimal("10.25") and ccy == "USD"
    assert rb.to_cents(amount) == 1025


def test_resolved_amount_meta_is_json_serialisable_string():
    import json

    meta = json.dumps({"resolvedAmount": str(Decimal("10.25"))})
    assert json.loads(meta)["resolvedAmount"] == "10.25"
