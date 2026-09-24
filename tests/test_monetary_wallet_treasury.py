"""Tests for the sovereign monetary ledger, wallet & treasury.

Covers services/shared/monetary_ledger.py (E024) and
services/shared/wallet_treasury.py (E027 / E028).
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import governance_constitution as gc  # noqa: E402
import koreid  # noqa: E402
import monetary_ledger as ml  # noqa: E402
import wallet_treasury as wt  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(n: str) -> str:
    return koreid.mint("ACC", "LEDGER", {"a": n}, when=FIXED)


class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, d):
        self.t = self.t + d


def _ledger(**kw):
    return ml.MonetaryLedger("LIFE", 1_000_000, clock=lambda: FIXED, **kw)


# ---- monetary ledger (E024) ----------------------------------------------


def test_mint_credits_holder_and_tracks_supply():
    led = _ledger()
    alice = _kid("alice")
    entry = led.mint(alice, "100.00", "corr-1")
    assert entry.id.startswith("KID-JRNL-LEDGER-")
    assert led.balance(alice) == Decimal("100.00")
    assert led.total_supply() == Decimal("100.00")
    assert led.balance(ml.ISSUER_ACCOUNT) == Decimal("-100.00")


def test_supply_cap_enforced():
    led = ml.MonetaryLedger("LIFE", 100, clock=lambda: FIXED)
    a = _kid("a")
    led.mint(a, "100", "c1")
    with pytest.raises(ml.LedgerError, match="supply cap"):
        led.mint(a, "0.01", "c2")


def test_transfer_moves_value_supply_neutral():
    led = _ledger()
    a, b = _kid("a"), _kid("b")
    led.mint(a, "100.00", "c1")
    led.transfer(a, b, "40.00", "c2")
    assert led.balance(a) == Decimal("60.00")
    assert led.balance(b) == Decimal("40.00")
    assert led.total_supply() == Decimal("100.00")


def test_insufficient_transfer_fails():
    led = _ledger()
    a, b = _kid("a"), _kid("b")
    led.mint(a, "10.00", "c1")
    with pytest.raises(ml.LedgerError, match="insufficient"):
        led.transfer(a, b, "20.00", "c2")


def test_burn_reduces_supply():
    led = _ledger()
    a = _kid("a")
    led.mint(a, "50.00", "c1")
    led.burn(a, "20.00", "c2")
    assert led.balance(a) == Decimal("30.00")
    assert led.total_supply() == Decimal("30.00")


def test_sub_quantum_amount_rejected():
    led = _ledger()
    a = _kid("a")
    with pytest.raises(ml.LedgerError, match="precision"):
        led.mint(a, "1.005", "c1")


def test_negative_or_zero_amount_rejected():
    led = _ledger()
    a = _kid("a")
    with pytest.raises(ml.LedgerError):
        led.mint(a, "0", "c1")
    with pytest.raises(ml.LedgerError):
        led.mint(a, "-5", "c1")


def test_correlation_id_required():
    led = _ledger()
    a = _kid("a")
    with pytest.raises(ml.LedgerError, match="correlation_id"):
        led.mint(a, "1.00", "")


def test_issuer_account_reserved():
    led = _ledger()
    with pytest.raises(koreid.KoreIdError):
        led.open_account(ml.ISSUER_ACCOUNT)  # not a valid KoreID anyway


def test_ledger_validate_chain_and_conservation():
    led = _ledger()
    a, b = _kid("a"), _kid("b")
    led.mint(a, "100.00", "c1")
    led.transfer(a, b, "30.00", "c2")
    led.burn(b, "10.00", "c3")
    assert led.validate() is True
    # lineage: entries chain parent->id
    j = led.journal()
    assert j[0]["parent"] == koreid.GENESIS_ROOT
    assert j[1]["parent"] == j[0]["id"]
    assert j[2]["parent"] == j[1]["id"]


def test_ledger_kernel_defence_in_depth():
    signer = koreid.mint("AGT", "GOV", {"s": "1"}, when=FIXED)
    charter = gc.MonetaryCharter(unit="LIFE", max_supply=200)
    const = gc.anchor_constitution(
        [gc.Article(1, "x", "y")], charter, [signer], when=FIXED
    )
    kernel = gc.ConstitutionKernel(const)
    led = ml.MonetaryLedger("LIFE", 1_000_000, kernel=kernel, clock=lambda: FIXED)
    a = _kid("a")
    led.mint(a, "150", "c1")
    # ledger cap is high, but the constitutional charter cap (200) blocks this
    with pytest.raises(gc.InvariantViolation):
        led.mint(a, "100", "c2")


# ---- wallet (E027) --------------------------------------------------------


def test_wallet_create_and_transfer():
    led = _ledger()
    svc = wt.WalletService(led, clock=lambda: FIXED)
    a, b = _kid("a"), _kid("b")
    svc.create(a)
    svc.create(b)
    led.mint(a, "100.00", "c0")
    svc.transfer(a, b, "25.00", "c1")
    assert svc.balance(a) == Decimal("75.00")
    assert svc.balance(b) == Decimal("25.00")


def test_wallet_daily_cap_enforced():
    clock = _Clock(FIXED)
    led = ml.MonetaryLedger("LIFE", 1_000_000, clock=clock)
    svc = wt.WalletService(led, clock=clock)
    a, b = _kid("a"), _kid("b")
    svc.create(a, daily_cap="50.00")
    svc.create(b)
    led.mint(a, "500.00", "c0")
    svc.transfer(a, b, "40.00", "c1")
    with pytest.raises(wt.WalletError, match="daily spend cap"):
        svc.transfer(a, b, "20.00", "c2")
    # after a day rolls over, cap resets
    clock.advance(timedelta(days=1, seconds=1))
    svc.transfer(a, b, "20.00", "c3")
    assert svc.balance(b) == Decimal("60.00")


def test_wallet_duplicate_rejected():
    led = _ledger()
    svc = wt.WalletService(led, clock=lambda: FIXED)
    a = _kid("a")
    svc.create(a)
    with pytest.raises(wt.WalletError, match="already exists"):
        svc.create(a)


def test_wallet_transfer_requires_wallets():
    led = _ledger()
    svc = wt.WalletService(led, clock=lambda: FIXED)
    a, b = _kid("a"), _kid("b")
    svc.create(a)
    led.mint(a, "10.00", "c0")
    with pytest.raises(wt.WalletError, match="no wallet"):
        svc.transfer(a, b, "1.00", "c1")


# ---- treasury (E028) ------------------------------------------------------


def _treasury(clock=None):
    clock = clock or (lambda: FIXED)
    led = ml.MonetaryLedger("LIFE", 10_000_000, clock=clock)
    acct = _kid("treasury")
    s1, s2, s3 = _kid("s1"), _kid("s2"), _kid("s3")
    led.mint(acct, "1000.00", "fund")
    tr = wt.Treasury(acct, led, [s1, s2, s3], clock=clock)
    return tr, led, (s1, s2, s3), acct


def test_treasury_envelope_and_multisig_disbursement():
    tr, led, (s1, s2, s3), acct = _treasury()
    recipient = _kid("grantee")
    led.open_account(recipient)
    tr.create_envelope("grants", "500.00")
    disb = tr.request_disbursement("grants", recipient, "200.00", "corr-x", quorum=2)
    tr.approve(disb.id, s1)
    # quorum not yet met
    with pytest.raises(wt.TreasuryError, match="quorum"):
        tr.execute(disb.id)
    tr.approve(disb.id, s2)
    tr.execute(disb.id)
    assert led.balance(recipient) == Decimal("200.00")
    assert tr.envelope("grants").remaining == Decimal("300.00")
    assert tr.balance() == Decimal("800.00")


def test_treasury_disbursement_over_envelope_rejected():
    tr, led, signers, acct = _treasury()
    r = _kid("r")
    led.open_account(r)
    tr.create_envelope("ops", "100.00")
    with pytest.raises(wt.TreasuryError, match="exceeds envelope"):
        tr.request_disbursement("ops", r, "150.00", "c1", quorum=1)


def test_treasury_envelope_over_balance_rejected():
    tr, led, signers, acct = _treasury()
    with pytest.raises(wt.TreasuryError, match="unallocated"):
        tr.create_envelope("huge", "5000.00")


def test_treasury_non_signer_cannot_approve():
    tr, led, (s1, s2, s3), acct = _treasury()
    r = _kid("r")
    led.open_account(r)
    tr.create_envelope("grants", "100.00")
    disb = tr.request_disbursement("grants", r, "10.00", "c1", quorum=1)
    outsider = _kid("outsider")
    with pytest.raises(wt.TreasuryError, match="not a treasury signer"):
        tr.approve(disb.id, outsider)


def test_treasury_double_approve_rejected():
    tr, led, (s1, s2, s3), acct = _treasury()
    r = _kid("r")
    led.open_account(r)
    tr.create_envelope("grants", "100.00")
    disb = tr.request_disbursement("grants", r, "10.00", "c1", quorum=2)
    tr.approve(disb.id, s1)
    with pytest.raises(wt.TreasuryError, match="already approved"):
        tr.approve(disb.id, s1)


def test_treasury_reject_blocks_execute():
    tr, led, (s1, s2, s3), acct = _treasury()
    r = _kid("r")
    led.open_account(r)
    tr.create_envelope("grants", "100.00")
    disb = tr.request_disbursement("grants", r, "10.00", "c1", quorum=1)
    tr.reject(disb.id, "denied")
    with pytest.raises(wt.TreasuryError, match="not pending"):
        tr.approve(disb.id, s1)
