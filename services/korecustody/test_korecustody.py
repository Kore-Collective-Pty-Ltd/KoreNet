"""KoreCustody domain aggregates — event-sourced tests (no stubs)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from domain import (
    AccountState,
    AssetInstrument,
    AssetState,
    CustodyAccount,
    CustodyError,
    Direction,
    InstructionState,
    SettlementInstruction,
    SettlementType,
    settlement_date,
)
from money import Money

CID = "test-corr-id"
ISIN = "US0378331005"
ISIN2 = "GB0002634946"
TRADE = date(2026, 7, 15)


# --------------------------------------------------------------- AssetInstrument


def test_register_validates_isin_and_defaults_country():
    asset, evt = AssetInstrument.register(
        isin="us0378331005",
        name="Apple Inc",
        asset_class="equity",
        currency="USD",
        correlation_id=CID,
    )
    assert asset.state == AssetState.REGISTERED
    assert asset.isin == "US0378331005"
    assert asset.country == "US"  # from ISIN prefix
    assert asset.aggregate_id == "US0378331005"
    assert evt.event_type == "korenet.custody.asset_registered.v1"


def test_register_rejects_bad_isin():
    with pytest.raises(CustodyError):
        AssetInstrument.register(
            isin="US0378331004",
            name="x",
            asset_class="equity",
            currency="USD",
            correlation_id=CID,
        )


def test_register_rejects_bad_asset_class():
    with pytest.raises(CustodyError):
        AssetInstrument.register(
            isin=ISIN,
            name="x",
            asset_class="crypto",
            currency="USD",
            correlation_id=CID,
        )


def test_asset_verify_suspend_reactivate_cycle():
    asset, e0 = AssetInstrument.register(
        isin=ISIN,
        name="Apple",
        asset_class="equity",
        currency="USD",
        correlation_id=CID,
    )
    e1 = asset.verify(correlation_id=CID)
    assert asset.state == AssetState.VERIFIED
    e2 = asset.suspend(reason="review", correlation_id=CID)
    assert asset.state == AssetState.SUSPENDED
    e3 = asset.reactivate(correlation_id=CID)
    assert asset.state == AssetState.VERIFIED
    rebuilt = AssetInstrument.rehydrate(asset.aggregate_id, [e0, e1, e2, e3])
    assert rebuilt.snapshot() == asset.snapshot()


def test_asset_cannot_verify_twice():
    asset, _ = AssetInstrument.register(
        isin=ISIN,
        name="Apple",
        asset_class="equity",
        currency="USD",
        correlation_id=CID,
    )
    asset.verify(correlation_id=CID)
    with pytest.raises(CustodyError):
        asset.verify(correlation_id=CID)


# --------------------------------------------------------------- CustodyAccount


def _active_account():
    acct, _ = CustodyAccount.open(
        owner="Fund A",
        custodian_bic="DEUTDEFF",
        base_currency="USD",
        correlation_id=CID,
    )
    acct.activate(correlation_id=CID)
    return acct


def test_open_requires_valid_bic():
    with pytest.raises(CustodyError):
        CustodyAccount.open(
            owner="F", custodian_bic="BAD", base_currency="USD", correlation_id=CID
        )


def test_credit_increases_holding():
    acct = _active_account()
    acct.credit_holding(isin=ISIN, quantity="1000", correlation_id=CID)
    acct.credit_holding(isin=ISIN, quantity="500", correlation_id=CID)
    assert acct.holdings[ISIN] == Decimal("1500")


def test_credit_requires_active():
    acct, _ = CustodyAccount.open(
        owner="F", custodian_bic="DEUTDEFF", base_currency="USD", correlation_id=CID
    )
    with pytest.raises(CustodyError):
        acct.credit_holding(isin=ISIN, quantity="1", correlation_id=CID)


def test_propose_debit_is_gated_and_does_not_reduce():
    acct = _active_account()
    acct.credit_holding(isin=ISIN, quantity="1000", correlation_id=CID)
    evt = acct.propose_debit(
        isin=ISIN, quantity="400", runbook_id="RB-CUSTODY-DEBIT-001", correlation_id=CID
    )
    assert evt.quantity == "400"
    # position unchanged — proposal only
    assert acct.holdings[ISIN] == Decimal("1000")


def test_propose_debit_insufficient_fails_closed():
    acct = _active_account()
    acct.credit_holding(isin=ISIN, quantity="100", correlation_id=CID)
    with pytest.raises(CustodyError):
        acct.propose_debit(
            isin=ISIN, quantity="101", runbook_id="RB", correlation_id=CID
        )


def test_account_suspend_blocks_credit_then_reactivate():
    acct = _active_account()
    acct.suspend(reason="kyc", correlation_id=CID)
    assert acct.state == AccountState.SUSPENDED
    with pytest.raises(CustodyError):
        acct.credit_holding(isin=ISIN, quantity="1", correlation_id=CID)
    acct.reactivate(correlation_id=CID)
    assert acct.state == AccountState.ACTIVE


def test_close_requires_flat_positions():
    acct = _active_account()
    acct.credit_holding(isin=ISIN, quantity="10", correlation_id=CID)
    with pytest.raises(CustodyError):
        acct.close(reason="done", correlation_id=CID)


def test_account_rehydrate_matches():
    acct2, e0 = CustodyAccount.open(
        owner="Fund B",
        custodian_bic="DEUTDEFF500",
        base_currency="EUR",
        correlation_id=CID,
    )
    e1 = acct2.activate(correlation_id=CID)
    e2 = acct2.credit_holding(isin=ISIN2, quantity="250", correlation_id=CID)
    rebuilt = CustodyAccount.rehydrate(acct2.aggregate_id, [e0, e1, e2])
    assert rebuilt.snapshot() == acct2.snapshot()
    assert rebuilt.holdings[ISIN2] == Decimal("250")


# --------------------------------------------------------------- SettlementInstruction


def test_settlement_date_t2():
    # Wed 2026-07-15 -> T+2 = Fri 2026-07-17
    assert settlement_date(TRADE) == date(2026, 7, 17)


def test_create_fop_and_lifecycle():
    inst, e0 = SettlementInstruction.create(
        account_id="acct-1",
        isin=ISIN,
        quantity="1000",
        direction="receive",
        settlement_type="fop",
        trade_date=TRADE,
        correlation_id=CID,
    )
    assert inst.state == InstructionState.CREATED
    assert inst.settlement_date == date(2026, 7, 17)
    assert inst.cash_amount is None
    e1 = inst.match(external_reference="CP-1", correlation_id=CID)
    e2 = inst.propose_settlement(runbook_id="RB-CUSTODY-SETTLE-001", correlation_id=CID)
    assert inst.state == InstructionState.SETTLEMENT_PROPOSED
    rebuilt = SettlementInstruction.rehydrate(inst.aggregate_id, [e0, e1, e2])
    assert rebuilt.snapshot() == inst.snapshot()


def test_create_dvp_requires_cash():
    with pytest.raises(CustodyError):
        SettlementInstruction.create(
            account_id="a",
            isin=ISIN,
            quantity="1",
            direction="deliver",
            settlement_type="dvp",
            trade_date=TRADE,
            correlation_id=CID,
        )


def test_create_fop_forbids_cash():
    with pytest.raises(CustodyError):
        SettlementInstruction.create(
            account_id="a",
            isin=ISIN,
            quantity="1",
            direction="deliver",
            settlement_type="fop",
            trade_date=TRADE,
            cash_amount=Money.of("100.00", "USD"),
            correlation_id=CID,
        )


def test_dvp_carries_cash_into_proposal():
    inst, _ = SettlementInstruction.create(
        account_id="a",
        isin=ISIN,
        quantity="1000",
        direction="deliver",
        settlement_type="dvp",
        trade_date=TRADE,
        cash_amount=Money.of("187500.00", "USD"),
        correlation_id=CID,
    )
    inst.match(correlation_id=CID)
    evt = inst.propose_settlement(runbook_id="RB", correlation_id=CID)
    assert evt.cash_amount == {"amount": "187500.00", "currency": "USD"}


def test_settlement_only_from_matched():
    inst, _ = SettlementInstruction.create(
        account_id="a",
        isin=ISIN,
        quantity="1",
        direction="receive",
        settlement_type="fop",
        trade_date=TRADE,
        correlation_id=CID,
    )
    with pytest.raises(CustodyError):
        inst.propose_settlement(runbook_id="RB", correlation_id=CID)


def test_cancel_and_reject_before_proposal():
    inst, _ = SettlementInstruction.create(
        account_id="a",
        isin=ISIN,
        quantity="1",
        direction="receive",
        settlement_type="fop",
        trade_date=TRADE,
        correlation_id=CID,
    )
    inst.cancel(reason="pulled", correlation_id=CID)
    assert inst.state == InstructionState.CANCELLED

    inst2, _ = SettlementInstruction.create(
        account_id="a",
        isin=ISIN,
        quantity="1",
        direction="receive",
        settlement_type="fop",
        trade_date=TRADE,
        correlation_id=CID,
    )
    inst2.match(correlation_id=CID)
    inst2.propose_settlement(runbook_id="RB", correlation_id=CID)
    with pytest.raises(CustodyError):
        inst2.cancel(reason="too late", correlation_id=CID)


def test_create_rejects_bad_direction():
    with pytest.raises(CustodyError):
        SettlementInstruction.create(
            account_id="a",
            isin=ISIN,
            quantity="1",
            direction="sideways",
            settlement_type="fop",
            trade_date=TRADE,
            correlation_id=CID,
        )


def test_envelope_shape():
    _, evt = AssetInstrument.register(
        isin=ISIN,
        name="Apple",
        asset_class="equity",
        currency="USD",
        correlation_id=CID,
    )
    env = evt.envelope()
    assert env["eventType"] == "korenet.custody.asset_registered.v1"
    assert env["source"] == "korecustody"
    assert env["payload"]["isin"] == ISIN
