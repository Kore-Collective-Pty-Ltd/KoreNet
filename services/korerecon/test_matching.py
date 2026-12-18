"""Tests for the KoreRecon matching engine — deterministic reconciliation."""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, localcontext
from itertools import permutations

import pytest
from matching import ReconError, reconcile
from money import Money, MoneyError


def usd(x: str) -> Money:
    return Money.of(x, "USD")


def rec(rid: str, key: str, amount: str) -> dict:
    return {"id": rid, "key": key, "amount": usd(amount)}


# --------------------------------------------------------------------- exact matching


def test_all_exact_matches_reconciled():
    internal = [rec("i1", "TXN-1", "100.00"), rec("i2", "TXN-2", "250.00")]
    external = [rec("e1", "TXN-1", "100.00"), rec("e2", "TXN-2", "250.00")]
    r = reconcile(internal, external, usd("0.00"), "USD")
    assert r["summary"]["matchedCount"] == 2
    assert r["summary"]["breakCount"] == 0
    assert r["summary"]["reconciled"] is True
    assert all(m["status"] == "EXACT" for m in r["matched"])


def test_matched_total():
    internal = [rec("i1", "TXN-1", "100.00")]
    external = [rec("e1", "TXN-1", "100.00")]
    r = reconcile(internal, external, usd("0.00"), "USD")
    assert r["summary"]["matchedTotal"] == {"amount": "100.00", "currency": "USD"}


@pytest.mark.parametrize("precision", [2, 6, 28])
def test_money_and_matching_are_independent_of_ambient_precision(precision):
    amount = usd("1234567890123456789012345678.90")
    with localcontext() as context:
        context.prec = precision
        assert amount.add(usd("0.01")).to_string() == "1234567890123456789012345678.91"
        assert amount.subtract(usd("0.01")).to_string() == "1234567890123456789012345678.89"
        assert Money.of(amount.amount.copy_negate(), "USD").abs() == amount
        result = reconcile(
            [rec("i1", "K", "1234567890123456789012345678.90"), rec("i2", "L", "0.01")],
            [rec("e1", "K", "1234567890123456789012345678.91"), rec("e2", "L", "0.01")],
            usd("0.01"), "USD",
        )
        assert result["summary"]["matchedTotal"]["amount"] == "1234567890123456789012345678.91"
        assert result["summary"]["reconciled"] is True
        assert context.prec == precision


def test_candidate_distance_uses_exact_arithmetic_under_low_precision():
    with localcontext() as context:
        context.prec = 2
        result = reconcile([rec("i", "K", "1000.00")],
                           [rec("far", "K", "0.00"), rec("near", "K", "1.00")],
                           usd("999.00"), "USD")
        assert result["matched"][0]["externalId"] == "near"
        assert result["matched"][0]["variance"]["amount"] == "999.00"


@pytest.mark.parametrize("value", ["NaN", "sNaN", "Infinity", "-Infinity"])
def test_nonfinite_money_fails_explicitly(value):
    with pytest.raises(MoneyError, match="finite"):
        Money.of(Decimal(value), "USD")


@pytest.mark.parametrize("currency,amount,increment,expected", [
    ("JPY", "999999999999999999999999999999", "1", "1000000000000000000000000000000"),
    ("KWD", "999999999999999999999999999.999", "0.001", "1000000000000000000000000000.000"),
    ("USD", "-999999999999999999999999999.99", "-0.01", "-1000000000000000000000000000.00"),
])
def test_arithmetic_preserves_currency_scale_and_ignores_ambient_exponent_limits(currency, amount, increment, expected):
    first = Money.of(amount, currency)
    second = Money.of(increment, currency)
    with localcontext() as context:
        context.prec = 2
        context.Emax = 2
        context.Emin = -2
        result = first.add(second)
        assert result.to_string() == expected
        assert result.subtract(second) == first
        assert context.prec == 2
        assert context.Emax == 2
        assert context.Emin == -2


# --------------------------------------------------------------------- tolerance matching


def test_within_tolerance_match():
    internal = [rec("i1", "TXN-1", "100.00")]
    external = [rec("e1", "TXN-1", "100.05")]
    r = reconcile(internal, external, usd("0.10"), "USD")
    assert r["summary"]["matchedCount"] == 1
    assert r["matched"][0]["status"] == "WITHIN_TOLERANCE"
    assert r["matched"][0]["variance"] == {"amount": "0.05", "currency": "USD"}


def test_exceeds_tolerance_is_amount_mismatch():
    internal = [rec("i1", "TXN-1", "100.00")]
    external = [rec("e1", "TXN-1", "105.00")]
    r = reconcile(internal, external, usd("0.10"), "USD")
    assert r["summary"]["matchedCount"] == 0
    assert r["summary"]["breakCount"] == 1
    assert r["breaks"][0]["reason"] == "AMOUNT_MISMATCH"
    assert r["breaks"][0]["variance"] == {"amount": "5.00", "currency": "USD"}


# --------------------------------------------------------------------- break classification


def test_missing_in_external():
    internal = [rec("i1", "TXN-1", "100.00")]
    external = []
    r = reconcile(internal, external, usd("0.00"), "USD")
    assert r["breaks"][0]["reason"] == "MISSING_IN_EXTERNAL"
    assert r["summary"]["reconciled"] is False


def test_missing_in_internal():
    internal = []
    external = [rec("e1", "TXN-1", "100.00")]
    r = reconcile(internal, external, usd("0.00"), "USD")
    assert r["breaks"][0]["reason"] == "MISSING_IN_INTERNAL"


def test_mixed_matches_and_breaks():
    internal = [
        rec("i1", "TXN-1", "100.00"),
        rec("i2", "TXN-2", "50.00"),
        rec("i3", "TXN-3", "75.00"),
    ]
    external = [
        rec("e1", "TXN-1", "100.00"),
        rec("e2", "TXN-2", "50.00"),
        rec("e4", "TXN-4", "999.00"),
    ]
    r = reconcile(internal, external, usd("0.00"), "USD")
    assert r["summary"]["matchedCount"] == 2
    reasons = sorted(b["reason"] for b in r["breaks"])
    assert reasons == ["MISSING_IN_EXTERNAL", "MISSING_IN_INTERNAL"]


# --------------------------------------------------------------------- determinism


def test_deterministic_ordering():
    internal = [rec("i2", "K", "100.00"), rec("i1", "K", "100.00")]
    external = [rec("e2", "K", "100.00"), rec("e1", "K", "100.00")]
    r1 = reconcile(internal, external, usd("0.00"), "USD")
    r2 = reconcile(
        list(reversed(internal)), list(reversed(external)), usd("0.00"), "USD"
    )
    assert r1["matched"] == r2["matched"]


# --------------------------------------------------------------------- validation


def test_negative_tolerance_raises():
    with pytest.raises(ReconError):
        reconcile([], [], usd("-1.00"), "USD")


def test_currency_mismatch_raises():
    internal = [{"id": "i1", "key": "K", "amount": Money.of("1.00", "EUR")}]
    with pytest.raises(ReconError):
        reconcile(internal, [], usd("0.00"), "USD")


def test_missing_id_raises():
    internal = [{"id": "", "key": "K", "amount": usd("1.00")}]
    with pytest.raises(ReconError):
        reconcile(internal, [], usd("0.00"), "USD")


def test_empty_sources_do_not_establish_reconciliation():
    with pytest.raises(ReconError, match="both inputs are empty"):
        reconcile([], [], usd("0.00"), "USD")


@pytest.mark.parametrize("side", ["internal", "external"])
@pytest.mark.parametrize("same_key", [True, False])
def test_duplicate_ids_are_rejected_before_matching(side, same_key):
    duplicate = [rec("duplicate", "K", "1.00"), rec("duplicate", "K" if same_key else "other", "2.00")]
    other = [rec("other", "K", "1.00")]
    internal, external = (duplicate, other) if side == "internal" else (other, duplicate)
    with pytest.raises(ReconError, match=f"duplicate {side} record id"):
        reconcile(internal, external, usd("0.00"), "USD")


@pytest.mark.parametrize("field", ["id", "key"])
@pytest.mark.parametrize("value", [None, True, 123, [], {}, "", " \t\n"])
def test_record_identifiers_are_not_coerced_or_blank(field, value):
    record = rec("i1", "K", "1.00")
    record[field] = value
    with pytest.raises(ReconError, match="nonblank string"):
        reconcile([record], [], usd("0.00"), "USD")


@pytest.mark.parametrize("value", [None, "records", {}, ()])
def test_non_list_source_is_rejected(value):
    with pytest.raises(ReconError, match="must be lists"):
        reconcile(value, [rec("e1", "K", "1.00")], usd("0.00"), "USD")


def test_matching_keys_can_repeat_with_distinct_ids_and_ids_can_repeat_across_sources():
    internal = [rec("same", "K", "1.00"), rec("second", "K", "2.00")]
    external = [rec("same", "K", "1.00"), rec("second", "K", "2.00")]
    result = reconcile(internal, external, usd("0.00"), "USD")
    assert result["summary"]["matchedCount"] == 2
    assert result["summary"]["reconciled"] is True


def test_invalid_money_error_does_not_echo_input():
    record = {"id": "private-record", "key": "private-key", "amount": {"amount": "private-amount", "currency": "USD"}}
    with pytest.raises(ReconError) as error:
        reconcile([record], [], usd("0.00"), "USD")
    assert "private" not in str(error.value)
    assert error.value.__cause__ is None


def test_complete_result_is_deterministic_for_matches_and_unmatched_external_records():
    internal = [rec("i2", "K", "2.00"), rec("i1", "K", "1.00")]
    external = [rec("e2", "K", "2.00"), rec("e1", "K", "1.00"), rec("e4", "Y", "5.00"), rec("e3", "X", "5.00")]
    expected = reconcile(internal, external, usd("0.00"), "USD")
    for internal_order in permutations(internal):
        for external_order in permutations(external):
            assert reconcile(list(internal_order), list(external_order), usd("0.00"), "USD") == expected
    assert [record["id"] for record in expected["breaks"]] == ["e3", "e4"]


def test_inputs_and_original_identifiers_are_preserved():
    internal = [{"id": " i1 ", "key": " K ", "amount": {"amount": "1.00", "currency": "USD"}, "metadata": {"source": "internal"}}]
    external = [rec("e1", " K ", "1.00")]
    original_internal = deepcopy(internal)
    original_external = deepcopy(external)
    result = reconcile(internal, external, usd("0.00"), "USD")
    assert result["matched"][0]["internalId"] == " i1 "
    assert result["matched"][0]["key"] == " K "
    assert internal == original_internal
    assert external == original_external


@pytest.mark.parametrize("record", [None, [], "private-source-record"])
def test_non_object_records_are_rejected_without_echoing_values(record):
    with pytest.raises(ReconError, match="must be an object") as error:
        reconcile([record], [], usd("0.00"), "USD")
    assert "private" not in str(error.value)
