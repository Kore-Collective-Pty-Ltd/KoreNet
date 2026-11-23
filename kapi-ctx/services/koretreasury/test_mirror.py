"""Read-only mirror projection tests."""

from __future__ import annotations

import pytest
from domain import (
    AccountOpened,
    CashAccount,
    LiquidityProfile,
    ProfileConfigured,
    SweepCreated,
    SweepInstruction,
    TreasuryError,
)
from mirror import build_treasury_snapshot
from money import Money
from store import EventPublisher, EventStore, Repository, event_from_envelope

CID = "mirror-test-correlation"


def usd(amount: str) -> Money:
    return Money.of(amount, "USD")


def test_snapshot_projects_exact_balance_and_liquidity_target():
    account, _ = CashAccount.open(
        name="Operating USD",
        currency="USD",
        opening_balance=usd("80000000.00"),
        correlation_id=CID,
    )
    profile, _ = LiquidityProfile.configure(
        currency="USD",
        target_buffer=usd("90000000.00"),
        minimum=usd("70000000.00"),
        correlation_id=CID,
    )

    snapshot = build_treasury_snapshot([account], [profile], [], CID)

    assert snapshot["accounts"][0]["available"] == "80000000.00"
    assert snapshot["obligations"] == [
        {
            "id": "liquidity-buffer:USD",
            "currency": "USD",
            "amount": "90000000.00",
            "direction": "OUTFLOW",
            "dueInHours": 0,
            "counterparty": None,
        }
    ]
    assert snapshot["executionMode"] == "read-only"


def test_snapshot_includes_only_approved_or_proposed_sweeps():
    source, _ = CashAccount.open(
        name="Source", currency="USD", opening_balance=usd("100.00"), correlation_id=CID
    )
    destination, _ = CashAccount.open(
        name="Destination", currency="USD", correlation_id=CID
    )
    draft, _ = SweepInstruction.create(
        from_account=source.aggregate_id,
        to_account=destination.aggregate_id,
        amount=usd("25.00"),
        correlation_id=CID,
    )
    approved, _ = SweepInstruction.create(
        from_account=source.aggregate_id,
        to_account="external-account",
        amount=usd("40.00"),
        correlation_id=CID,
    )
    approved.approve(approver="treasury-ops", correlation_id=CID)

    snapshot = build_treasury_snapshot(
        [source, destination], [], [draft, approved], CID
    )

    assert [item["id"] for item in snapshot["obligations"]] == [
        f"{approved.aggregate_id}:outflow"
    ]


def test_invalid_explicit_fx_configuration_fails_closed(monkeypatch):
    monkeypatch.setenv("KORETREASURY_FX_RATES_JSON", '[{"pair":"USD/EUR","rate":0}]')
    with pytest.raises(TreasuryError):
        build_treasury_snapshot([], [], [], CID)


def test_event_envelope_round_trip_and_typed_repository_listing():
    account, account_event = CashAccount.open(
        name="Operating USD", currency="USD", correlation_id=CID
    )
    sweep, sweep_event = SweepInstruction.create(
        from_account="source",
        to_account="destination",
        amount=usd("1.00"),
        correlation_id=CID,
    )
    decoded = event_from_envelope(account_event.envelope())
    assert decoded == account_event

    store = EventStore()
    publisher = EventPublisher()
    accounts = Repository(store, publisher, CashAccount.rehydrate, AccountOpened)
    sweeps = Repository(store, publisher, SweepInstruction.rehydrate, SweepCreated)
    accounts.save_new(account.aggregate_id, [account_event])
    sweeps.save_new(sweep.aggregate_id, [sweep_event])

    assert [item.aggregate_id for item in accounts.list_all()] == [account.aggregate_id]
    assert [item.aggregate_id for item in sweeps.list_all()] == [sweep.aggregate_id]
