"""KoreCollateral domain aggregates — event-sourced tests (no stubs)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from domain import (
    AgreementState,
    CallState,
    CollateralAgreement,
    CollateralError,
    CollateralPosition,
    MarginCall,
    PositionState,
)
from money import Money

CID = "test-corr-id"


# --------------------------------------------------------------- CollateralAgreement


def _draft_agreement():
    return CollateralAgreement.draft(
        party_a="Bank A",
        party_b="Fund B",
        base_currency="USD",
        threshold=Money.of("100000.00", "USD"),
        mta=Money.of("50000.00", "USD"),
        correlation_id=CID,
    )


def test_draft_and_activate_and_haircut():
    agr, e0 = _draft_agreement()
    assert agr.state == AgreementState.DRAFT
    e1 = agr.set_haircut(asset_class="govt_bond", haircut="0.02", correlation_id=CID)
    e2 = agr.activate(correlation_id=CID)
    assert agr.state == AgreementState.ACTIVE
    assert agr.haircut_for("govt_bond") == Decimal("0.02")
    rebuilt = CollateralAgreement.rehydrate(agr.aggregate_id, [e0, e1, e2])
    assert rebuilt.snapshot() == agr.snapshot()


def test_draft_rejects_same_party():
    with pytest.raises(CollateralError):
        CollateralAgreement.draft(
            party_a="X",
            party_b="X",
            base_currency="USD",
            threshold=Money.zero("USD"),
            mta=Money.zero("USD"),
            correlation_id=CID,
        )


def test_threshold_currency_must_match_base():
    with pytest.raises(CollateralError):
        CollateralAgreement.draft(
            party_a="A",
            party_b="B",
            base_currency="USD",
            threshold=Money.of("1.00", "EUR"),
            mta=Money.zero("USD"),
            correlation_id=CID,
        )


def test_set_haircut_bad_class_and_value():
    agr, _ = _draft_agreement()
    with pytest.raises(CollateralError):
        agr.set_haircut(asset_class="crypto", haircut="0.02", correlation_id=CID)
    with pytest.raises(CollateralError):
        agr.set_haircut(asset_class="equity", haircut="1.5", correlation_id=CID)


def test_amend_only_when_active():
    agr, _ = _draft_agreement()
    with pytest.raises(CollateralError):
        agr.amend_terms(
            threshold=Money.of("1.00", "USD"), mta=Money.zero("USD"), correlation_id=CID
        )
    agr.activate(correlation_id=CID)
    agr.amend_terms(
        threshold=Money.of("200000.00", "USD"),
        mta=Money.of("25000.00", "USD"),
        correlation_id=CID,
    )
    assert agr.threshold == Money.of("200000.00", "USD")


def test_terminate():
    agr, _ = _draft_agreement()
    agr.terminate(reason="wound down", correlation_id=CID)
    assert agr.state == AgreementState.TERMINATED
    with pytest.raises(CollateralError):
        agr.terminate(reason="again", correlation_id=CID)


# --------------------------------------------------------------- CollateralPosition


def _open_position(exposure="1000000.00"):
    return CollateralPosition.open(
        agreement_id="agr-1",
        base_currency="USD",
        exposure=Money.of(exposure, "USD"),
        threshold=Money.of("100000.00", "USD"),
        mta=Money.of("50000.00", "USD"),
        correlation_id=CID,
    )


def test_open_and_pledge_valuation():
    pos, _ = _open_position()
    pos.pledge(
        asset_class="govt_bond",
        market_value=Money.of("500000.00", "USD"),
        haircut="0.02",
        correlation_id=CID,
    )
    # 500,000 * (1 - 0.02) = 490,000
    assert pos.posted_collateral == Money.of("490000.00", "USD")


def test_margin_call_proposed_when_undercollateralized():
    pos, _ = _open_position()
    pos.pledge(
        asset_class="govt_bond",
        market_value=Money.of("500000.00", "USD"),
        haircut="0.00",
        correlation_id=CID,
    )
    # credit support 900,000; posted 500,000; shortfall 400,000 -> call
    evt = pos.propose_margin_call(
        runbook_id="RB-COLLATERAL-MARGINCALL-001", correlation_id=CID
    )
    assert evt.call_amount == {"amount": "400000.00", "currency": "USD"}
    # position collateral unchanged by proposal
    assert pos.posted_collateral == Money.of("500000.00", "USD")


def test_no_margin_call_when_covered():
    pos, _ = _open_position(exposure="400000.00")
    pos.pledge(
        asset_class="cash",
        market_value=Money.of("500000.00", "USD"),
        haircut="0.00",
        correlation_id=CID,
    )
    with pytest.raises(CollateralError):
        pos.propose_margin_call(runbook_id="RB", correlation_id=CID)


def test_update_exposure_changes_margin():
    pos, _ = _open_position(exposure="100000.00")
    pos.pledge(
        asset_class="cash",
        market_value=Money.of("100000.00", "USD"),
        haircut="0.00",
        correlation_id=CID,
    )
    # covered initially; raise exposure to trigger a call
    pos.update_exposure(exposure=Money.of("1000000.00", "USD"), correlation_id=CID)
    st = pos.margin()
    assert st["callRequired"] is True


def test_position_snapshot_includes_live_margin():
    pos, _ = _open_position()
    snap = pos.snapshot()
    assert "margin" in snap and snap["margin"]["callRequired"] is True


def test_position_rehydrate_matches():
    pos, e0 = _open_position()
    e1 = pos.pledge(
        asset_class="govt_bond",
        market_value=Money.of("500000.00", "USD"),
        haircut="0.02",
        correlation_id=CID,
    )
    e2 = pos.update_exposure(exposure=Money.of("600000.00", "USD"), correlation_id=CID)
    rebuilt = CollateralPosition.rehydrate(pos.aggregate_id, [e0, e1, e2])
    assert rebuilt.snapshot() == pos.snapshot()


def test_pledge_currency_mismatch():
    pos, _ = _open_position()
    with pytest.raises(CollateralError):
        pos.pledge(
            asset_class="cash",
            market_value=Money.of("1.00", "EUR"),
            haircut="0.00",
            correlation_id=CID,
        )


def test_close_blocks_further_ops():
    pos, _ = _open_position()
    pos.close(reason="done", correlation_id=CID)
    assert pos.state == PositionState.CLOSED
    with pytest.raises(CollateralError):
        pos.pledge(
            asset_class="cash",
            market_value=Money.of("1.00", "USD"),
            haircut="0.00",
            correlation_id=CID,
        )


# --------------------------------------------------------------- MarginCall


def _issue_call():
    return MarginCall.issue(
        agreement_id="agr-1",
        position_id="pos-1",
        direction="deliver",
        call_amount=Money.of("400000.00", "USD"),
        correlation_id=CID,
    )


def test_call_lifecycle_to_settlement_proposed():
    call, e0 = _issue_call()
    assert call.state == CallState.ISSUED
    e1 = call.agree(correlation_id=CID)
    e2 = call.propose_settlement(
        runbook_id="RB-COLLATERAL-SETTLE-001", correlation_id=CID
    )
    assert call.state == CallState.SETTLEMENT_PROPOSED
    rebuilt = MarginCall.rehydrate(call.aggregate_id, [e0, e1, e2])
    assert rebuilt.snapshot() == call.snapshot()


def test_call_requires_positive_amount():
    with pytest.raises(CollateralError):
        MarginCall.issue(
            agreement_id="a",
            position_id="p",
            direction="deliver",
            call_amount=Money.zero("USD"),
            correlation_id=CID,
        )


def test_call_bad_direction():
    with pytest.raises(CollateralError):
        MarginCall.issue(
            agreement_id="a",
            position_id="p",
            direction="sideways",
            call_amount=Money.of("1.00", "USD"),
            correlation_id=CID,
        )


def test_settlement_only_from_agreed():
    call, _ = _issue_call()
    with pytest.raises(CollateralError):
        call.propose_settlement(runbook_id="RB", correlation_id=CID)


def test_dispute_from_issued():
    call, _ = _issue_call()
    call.dispute(
        reason="valuation",
        disputed_amount=Money.of("350000.00", "USD"),
        correlation_id=CID,
    )
    assert call.state == CallState.DISPUTED


def test_envelope_shape():
    _, evt = _issue_call()
    env = evt.envelope()
    assert env["eventType"] == "korenet.collateral.margin_call_issued.v1"
    assert env["source"] == "korecollateral"
    assert env["payload"]["call_amount"] == {"amount": "400000.00", "currency": "USD"}
