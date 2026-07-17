"""Tests for the KoreRecon matching engine — deterministic reconciliation."""

from __future__ import annotations

import pytest
from matching import ReconError, reconcile
from money import Money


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
