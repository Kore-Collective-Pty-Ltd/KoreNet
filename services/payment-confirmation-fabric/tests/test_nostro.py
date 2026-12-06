"""Nostro engine tests — expectation derivation + deterministic matching."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pcf.nostro import MatchState, expectation, match

PAY = {
    "uetr": "u-1",
    "direction": "OUT",
    "currency": "ZAR",
    "expected_gross_amount": "1100000000000.0000",
    "value_date_expected": "2026-09-30",
    "payee_bic": "SBZAZAJJ",
    "receiving_account": "420929371",
}


def test_expectation_fields():
    e = expectation(PAY)
    assert e.direction == "DEBIT" and e.currency == "ZAR"
    assert e.correspondent == "SBZAZAJJ" and e.account == "420929371"


def test_no_uetr_no_expectation():
    assert expectation({"kore_id": "x"}) is None


def test_unmatched_when_no_entries():
    s, hit = match(expectation(PAY), [])
    assert s == MatchState.UNMATCHED_EXPECTED and hit is None


def test_uetr_match():
    e = expectation(PAY)
    s, hit = match(
        e,
        [
            {
                "uetr": "u-1",
                "credit_debit": "D",
                "amount": "1100000000000.0000",
                "currency": "ZAR",
                "value_date": "2026-09-30",
                "account": "420929371",
            }
        ],
    )
    assert s == MatchState.MATCHED and hit["uetr"] == "u-1"


def test_narrative_carrying_uetr_matches():
    s, hit = match(
        expectation(PAY),
        [
            {
                "uetr": None,
                "narrative": "pmt u-1 ref",
                "credit_debit": "D",
                "amount": "1100000000000.0000",
                "currency": "ZAR",
                "value_date": "2026-09-30",
                "account": "420929371",
            }
        ],
    )
    assert s == MatchState.MATCHED


def test_amount_alone_never_matches():
    s, hit = match(
        expectation(PAY),
        [
            {
                "uetr": "other",
                "credit_debit": "D",
                "amount": "1100000000000.0000",
                "currency": "ZAR",
            }
        ],
    )
    assert s == MatchState.UNMATCHED_EXPECTED


def test_wrong_account_is_account_break():
    s, hit = match(
        expectation(PAY),
        [
            {
                "uetr": "u-1",
                "credit_debit": "D",
                "amount": "1100000000000.0000",
                "currency": "ZAR",
                "value_date": "2026-09-30",
                "account": "999999999",
            }
        ],
    )
    assert s == MatchState.ACCOUNT_BREAK and hit["account"] == "999999999"


def test_amount_break():
    s, _ = match(
        expectation(PAY),
        [
            {
                "uetr": "u-1",
                "credit_debit": "D",
                "amount": "900000000000",
                "currency": "ZAR",
                "value_date": "2026-09-30",
                "account": "420929371",
            }
        ],
    )
    assert s == MatchState.AMOUNT_BREAK


def test_fee_variance_window():
    s, _ = match(
        expectation(PAY),
        [
            {
                "uetr": "u-1",
                "credit_debit": "D",
                "amount": "1099995000000",
                "currency": "ZAR",  # 0.00045% diff
                "value_date": "2026-09-30",
                "account": "420929371",
            }
        ],
    )
    assert s == MatchState.FEE_VARIANCE


def test_currency_break():
    s, _ = match(
        expectation(PAY),
        [
            {
                "uetr": "u-1",
                "credit_debit": "D",
                "amount": "1100000000000",
                "currency": "USD",
                "value_date": "2026-09-30",
                "account": "420929371",
            }
        ],
    )
    assert s == MatchState.CURRENCY_BREAK


def test_duplicate():
    s, _ = match(expectation(PAY), [{"uetr": "u-1"}, {"uetr": "u-1"}])
    assert s == MatchState.DUPLICATE
