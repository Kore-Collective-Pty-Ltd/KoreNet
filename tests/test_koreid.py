"""Tests for the canonical KoreID primitive (services/shared/koreid.py)."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
from koreid import GENESIS_ROOT, KoreIdError  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def test_mint_format():
    kid = koreid.mint("TXN", "PAY", {"amount": "100.00", "ccy": "ZAR"}, when=FIXED)
    assert kid.startswith("KID-TXN-PAY-20260704-")
    parts = kid.split("-")
    assert len(parts) == 5
    assert len(parts[4]) == 16
    assert koreid.is_valid(kid)


def test_mint_lowercases_normalised_to_upper():
    kid = koreid.mint("txn", "pay", {"a": 1}, when=FIXED)
    assert kid.startswith("KID-TXN-PAY-")


def test_mint_is_deterministic():
    payload = {"b": 2, "a": 1}
    k1 = koreid.mint("TXN", "PAY", payload, parent=GENESIS_ROOT, when=FIXED)
    k2 = koreid.mint("TXN", "PAY", {"a": 1, "b": 2}, parent=GENESIS_ROOT, when=FIXED)
    assert k1 == k2  # key order must not matter (canonical serialisation)


def test_mint_payload_change_changes_hash():
    k1 = koreid.mint("TXN", "PAY", {"amount": "100"}, when=FIXED)
    k2 = koreid.mint("TXN", "PAY", {"amount": "101"}, when=FIXED)
    assert k1 != k2


def test_parent_link_binds_hash():
    root = koreid.mint("ACC", "LEDGER", {"acct": "1"}, when=FIXED)
    child_a = koreid.mint("TXN", "PAY", {"x": 1}, parent=root, when=FIXED)
    child_b = koreid.mint("TXN", "PAY", {"x": 1}, parent=GENESIS_ROOT, when=FIXED)
    assert child_a != child_b  # lineage is part of the commitment


def test_mint_rejects_bad_parent():
    with pytest.raises(KoreIdError):
        koreid.mint("TXN", "PAY", {"x": 1}, parent="not-a-koreid")


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "TXN-PAY",
        "KID-TXN-PAY-2026-07-04-abcd",
        "KID--PAY-20260704-" + "a" * 16,
        "nope",
    ],
)
def test_parse_rejects_malformed(bad):
    with pytest.raises(KoreIdError):
        koreid.parse(bad)
    assert not koreid.is_valid(bad)


def test_parse_rejects_bad_date():
    with pytest.raises(KoreIdError):
        koreid.parse("KID-TXN-PAY-20261345-" + "a" * 16)  # month 13, day 45


def test_parse_roundtrip():
    kid = koreid.mint("DOC", "VAULT", {"n": 1}, when=FIXED)
    parsed = koreid.parse(kid)
    assert parsed.type == "DOC"
    assert parsed.domain == "VAULT"
    assert parsed.date == "20260704"
    assert str(parsed) == kid


def test_verify_detects_tamper():
    payload = {"amount": "500", "beneficiary": "ACME"}
    kid = koreid.mint("TXN", "PAY", payload, parent=GENESIS_ROOT, when=FIXED)
    assert koreid.verify(kid, "TXN", "PAY", payload, parent=GENESIS_ROOT)
    # tampered payload
    assert not koreid.verify(
        kid,
        "TXN",
        "PAY",
        {"amount": "5000", "beneficiary": "ACME"},
        parent=GENESIS_ROOT,
    )
    # wrong domain
    assert not koreid.verify(kid, "TXN", "SETTLE", payload, parent=GENESIS_ROOT)
    # wrong parent lineage
    assert not koreid.verify(
        kid, "TXN", "PAY", payload, parent="KID-ACC-LEDGER-20260704-" + "a" * 16
    )


def test_require_koreid_enforcement():
    good = {"kore_id": koreid.mint("TXN", "PAY", {"x": 1}, when=FIXED), "amount": "1"}
    assert koreid.require_koreid(good) == good["kore_id"]
    with pytest.raises(KoreIdError):
        koreid.require_koreid({"amount": "1"})  # missing
    with pytest.raises(KoreIdError):
        koreid.require_koreid({"kore_id": "bogus"})  # invalid
    with pytest.raises(KoreIdError):
        koreid.require_koreid({"kore_id": ""})  # empty


def test_enforce_fields():
    kid = koreid.mint("TXN", "PAY", {"x": 1}, when=FIXED)
    rec = {
        "kore_id": kid,
        "parent_id": koreid.mint("ACC", "LEDGER", {"y": 1}, when=FIXED),
    }
    koreid.enforce_fields(rec, ["kore_id", "parent_id"])  # no raise
    with pytest.raises(KoreIdError):
        koreid.enforce_fields(
            {"kore_id": kid}, ["kore_id", "parent_id"]
        )  # parent_id missing
