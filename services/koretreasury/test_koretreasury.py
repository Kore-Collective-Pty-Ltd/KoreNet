"""Tests for the KoreTreasury domain — aggregates, transitions, propose-only."""

from __future__ import annotations

import pytest
from domain import (
    CashAccount,
    LiquidityProfile,
    SweepInstruction,
    TreasuryError,
)
from money import Money


def usd(x: str) -> Money:
    return Money.of(x, "USD")


CID = "test-correlation"


# --------------------------------------------------------------------- CashAccount


def test_account_open_defaults_zero_balance():
    acct, evt = CashAccount.open(name="Ops USD", currency="USD", correlation_id=CID)
    assert acct.state.value == "open"
    assert acct.balance == usd("0.00")
    assert evt.event_type == "korenet.treasury.account_opened.v1"


def test_account_open_with_opening_balance():
    acct, _ = CashAccount.open(
        name="Ops", currency="USD", opening_balance=usd("500.00"), correlation_id=CID
    )
    assert acct.balance == usd("500.00")


def test_account_open_negative_opening_raises():
    with pytest.raises(TreasuryError):
        CashAccount.open(
            name="Ops", currency="USD", opening_balance=usd("-1.00"), correlation_id=CID
        )


def test_account_credit_and_debit_balance():
    acct, _ = CashAccount.open(name="Ops", currency="USD", correlation_id=CID)
    acct.credit(amount=usd("100.00"), correlation_id=CID)
    assert acct.balance == usd("100.00")
    acct.debit(amount=usd("30.00"), correlation_id=CID)
    assert acct.balance == usd("70.00")


def test_account_debit_overdraw_raises():
    acct, _ = CashAccount.open(name="Ops", currency="USD", correlation_id=CID)
    acct.credit(amount=usd("10.00"), correlation_id=CID)
    with pytest.raises(TreasuryError):
        acct.debit(amount=usd("50.00"), correlation_id=CID)


def test_account_currency_mismatch_raises():
    acct, _ = CashAccount.open(name="Ops", currency="USD", correlation_id=CID)
    with pytest.raises(TreasuryError):
        acct.credit(amount=Money.of("10.00", "EUR"), correlation_id=CID)


def test_account_frozen_blocks_movement():
    acct, _ = CashAccount.open(name="Ops", currency="USD", correlation_id=CID)
    acct.freeze(reason="investigation", correlation_id=CID)
    assert acct.state.value == "frozen"
    with pytest.raises(TreasuryError):
        acct.credit(amount=usd("1.00"), correlation_id=CID)
    acct.unfreeze(correlation_id=CID)
    acct.credit(amount=usd("1.00"), correlation_id=CID)
    assert acct.balance == usd("1.00")


def test_account_close_requires_zero_balance():
    acct, _ = CashAccount.open(
        name="Ops", currency="USD", opening_balance=usd("5.00"), correlation_id=CID
    )
    with pytest.raises(TreasuryError):
        acct.close(correlation_id=CID)
    acct.debit(amount=usd("5.00"), correlation_id=CID)
    acct.close(correlation_id=CID)
    assert acct.state.value == "closed"


def test_account_rehydrate_matches():
    acct, e0 = CashAccount.open(name="Ops", currency="USD", correlation_id=CID)
    e1 = acct.credit(amount=usd("100.00"), correlation_id=CID)
    e2 = acct.debit(amount=usd("40.00"), correlation_id=CID)
    rebuilt = CashAccount.rehydrate(acct.aggregate_id, [e0, e1, e2])
    assert rebuilt.snapshot() == acct.snapshot()


# --------------------------------------------------------------------- LiquidityProfile


def test_profile_configure_and_assess_surplus():
    prof, _ = LiquidityProfile.configure(
        currency="USD",
        target_buffer=usd("200.00"),
        minimum=usd("100.00"),
        correlation_id=CID,
    )
    a = prof.assess(usd("350.00"))
    assert a["status"] == "SURPLUS"
    assert a["sweepable"] == {"amount": "150.00", "currency": "USD"}


def test_profile_minimum_exceeds_target_raises():
    with pytest.raises(TreasuryError):
        LiquidityProfile.configure(
            currency="USD",
            target_buffer=usd("100.00"),
            minimum=usd("200.00"),
            correlation_id=CID,
        )


def test_profile_propose_rebalance_is_gated_and_stops():
    prof, _ = LiquidityProfile.configure(
        currency="USD",
        target_buffer=usd("200.00"),
        minimum=usd("100.00"),
        correlation_id=CID,
    )
    evt = prof.propose_rebalance(
        usd("50.00"), runbook_id="RB-TREASURY-REBALANCE-001", correlation_id=CID
    )
    assert prof.state.value == "rebalance_proposed"
    assert evt.status == "BREACH"
    assert evt.amount == {"amount": "150.00", "currency": "USD"}
    # no further rebalance from a proposed state
    with pytest.raises(TreasuryError):
        prof.propose_rebalance(
            usd("50.00"), runbook_id="RB-TREASURY-REBALANCE-001", correlation_id=CID
        )


def test_profile_rebalance_at_target_raises():
    prof, _ = LiquidityProfile.configure(
        currency="USD",
        target_buffer=usd("200.00"),
        minimum=usd("100.00"),
        correlation_id=CID,
    )
    with pytest.raises(TreasuryError):
        prof.propose_rebalance(
            usd("200.00"), runbook_id="RB-TREASURY-REBALANCE-001", correlation_id=CID
        )


def test_profile_update_buffers():
    prof, _ = LiquidityProfile.configure(
        currency="USD",
        target_buffer=usd("200.00"),
        minimum=usd("100.00"),
        correlation_id=CID,
    )
    prof.update_buffers(
        target_buffer=usd("500.00"), minimum=usd("250.00"), correlation_id=CID
    )
    assert prof.target_buffer == usd("500.00")
    assert prof.minimum == usd("250.00")


# --------------------------------------------------------------------- SweepInstruction


def test_sweep_full_lifecycle_propose_only():
    sweep, _ = SweepInstruction.create(
        from_account="acct-a",
        to_account="acct-b",
        amount=usd("1000.00"),
        purpose="buffer top-up",
        correlation_id=CID,
    )
    assert sweep.state.value == "draft"
    sweep.approve(approver="treasury-ops", correlation_id=CID)
    assert sweep.state.value == "approved"
    evt = sweep.propose_settlement(
        runbook_id="RB-TREASURY-SWEEP-001", correlation_id=CID
    )
    assert sweep.state.value == "settlement_proposed"
    assert evt.runbook_id == "RB-TREASURY-SWEEP-001"
    sweep.mark_settled(
        settlement_reference="SET-123",
        decision={
            "decision_id": "KID-IOD-test",
            "decision": "accept_for_purpose",
            "scope": "treasury.sweep_settlement",
            "decider": "runbook-executor",
        },
        correlation_id=CID,
    )
    assert sweep.state.value == "settled"


def test_sweep_same_account_raises():
    with pytest.raises(TreasuryError):
        SweepInstruction.create(
            from_account="a", to_account="a", amount=usd("1.00"), correlation_id=CID
        )


def test_sweep_propose_requires_approval():
    sweep, _ = SweepInstruction.create(
        from_account="a", to_account="b", amount=usd("1.00"), correlation_id=CID
    )
    with pytest.raises(TreasuryError):
        sweep.propose_settlement(runbook_id="RB-TREASURY-SWEEP-001", correlation_id=CID)


def test_sweep_cancel_before_settle():
    sweep, _ = SweepInstruction.create(
        from_account="a", to_account="b", amount=usd("1.00"), correlation_id=CID
    )
    sweep.cancel(reason="duplicate", correlation_id=CID)
    assert sweep.state.value == "cancelled"
    with pytest.raises(TreasuryError):
        sweep.approve(approver="x", correlation_id=CID)


def test_sweep_negative_amount_raises():
    with pytest.raises(TreasuryError):
        SweepInstruction.create(
            from_account="a", to_account="b", amount=usd("-5.00"), correlation_id=CID
        )


# --------------------------------------------------------------------- event envelope


def test_envelope_shape_uses_snake_case_payload():
    sweep, evt = SweepInstruction.create(
        from_account="acct-a",
        to_account="acct-b",
        amount=usd("1000.00"),
        correlation_id=CID,
    )
    env = evt.envelope()
    assert env["eventType"] == "korenet.treasury.sweep_created.v1"
    assert env["source"] == "koretreasury"
    assert env["correlationId"] == CID
    # payload uses raw snake_case field names, not camelCase
    assert env["payload"]["from_account"] == "acct-a"
    assert env["payload"]["to_account"] == "acct-b"
    assert env["payload"]["amount"] == {"amount": "1000.00", "currency": "USD"}
