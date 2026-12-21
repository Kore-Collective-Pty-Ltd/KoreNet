"""Tests for the KoreGL double-entry accounting engine — exact ledger math."""

from __future__ import annotations

import pytest
from ledger import (
    LedgerError,
    account_balance,
    normal_side,
    trial_balance,
    validate_balanced,
)
from money import Money


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- normal_side


def test_normal_side_debit_normal():
    assert normal_side("asset") == "debit"
    assert normal_side("expense") == "debit"


def test_normal_side_credit_normal():
    assert normal_side("liability") == "credit"
    assert normal_side("equity") == "credit"
    assert normal_side("revenue") == "credit"


def test_normal_side_unknown_raises():
    with pytest.raises(LedgerError):
        normal_side("magic")


# --------------------------------------------------------------------- validate_balanced


def test_validate_balanced_ok():
    d, c = validate_balanced(
        [("debit", usd("100.00")), ("credit", usd("100.00"))], "USD"
    )
    assert d == usd("100.00")
    assert c == usd("100.00")


def test_validate_balanced_multi_line():
    d, c = validate_balanced(
        [
            ("debit", usd("70.00")),
            ("debit", usd("30.00")),
            ("credit", usd("100.00")),
        ],
        "USD",
    )
    assert d == usd("100.00") == c


def test_validate_unbalanced_raises():
    with pytest.raises(LedgerError):
        validate_balanced([("debit", usd("100.00")), ("credit", usd("90.00"))], "USD")


def test_validate_single_line_raises():
    with pytest.raises(LedgerError):
        validate_balanced([("debit", usd("100.00"))], "USD")


def test_validate_zero_total_raises():
    with pytest.raises(LedgerError):
        validate_balanced([("debit", usd("0.00")), ("credit", usd("0.00"))], "USD")


def test_validate_bad_side_raises():
    with pytest.raises(LedgerError):
        validate_balanced([("dr", usd("100.00")), ("credit", usd("100.00"))], "USD")


def test_validate_currency_mismatch_raises():
    with pytest.raises(LedgerError):
        validate_balanced(
            [("debit", usd("100.00")), ("credit", Money.of("100.00", "EUR"))], "USD"
        )


# --------------------------------------------------------------------- account_balance


def test_balance_debit_normal():
    # asset: debits - credits
    assert account_balance("asset", usd("100.00"), usd("30.00")) == usd("70.00")


def test_balance_credit_normal():
    # liability: credits - debits
    assert account_balance("liability", usd("30.00"), usd("100.00")) == usd("70.00")


def test_balance_can_be_negative():
    assert account_balance("asset", usd("30.00"), usd("100.00")) == usd("-70.00")


# --------------------------------------------------------------------- trial_balance


def test_trial_balance_ok():
    accts = [
        {"debit": usd("100.00"), "credit": usd("0.00")},
        {"debit": usd("0.00"), "credit": usd("100.00")},
    ]
    tb = trial_balance(accts, "USD")
    assert tb["balanced"] is True
    assert tb["debitTotal"] == {"amount": "100.00", "currency": "USD"}
    assert tb["creditTotal"] == {"amount": "100.00", "currency": "USD"}


def test_trial_balance_unbalanced_raises():
    accts = [
        {"debit": usd("100.00"), "credit": usd("0.00")},
        {"debit": usd("0.00"), "credit": usd("90.00")},
    ]
    with pytest.raises(LedgerError):
        trial_balance(accts, "USD")


def test_trial_balance_empty_is_balanced():
    tb = trial_balance([], "USD")
    assert tb["balanced"] is True
