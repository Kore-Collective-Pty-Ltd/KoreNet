"""Tests for the KoreFees domain — aggregates, transitions, propose-only."""

from __future__ import annotations

import pytest
from domain import (
    FeeAssessment,
    FeeDomainError,
    FeeSchedule,
    Rebate,
)
from money import Money

CID = "test-correlation"


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- FeeSchedule


def test_schedule_rules_and_quote():
    sch, _ = FeeSchedule.create(name="std", currency="USD", correlation_id=CID)
    sch.add_rule(
        code="WIRE",
        method="flat",
        params={"amount": usd("25.00").to_dict()},
        correlation_id=CID,
    )
    sch.add_rule(
        code="FX", method="percentage", params={"rate": "0.015"}, correlation_id=CID
    )
    sch.add_rule(
        code="TIER",
        method="tiered",
        params={"tiers": [["1000", "0.02"], [None, "0.01"]]},
        correlation_id=CID,
    )
    sch.publish(correlation_id=CID)
    assert sch.state.value == "published"
    assert sch.quote("WIRE", usd("999.99")) == usd("25.00")
    assert sch.quote("FX", usd("1000.00")) == usd("15.00")
    # 1000*0.02 + 1000*0.01 = 30.00
    assert sch.quote("TIER", usd("2000.00")) == usd("30.00")


def test_schedule_percentage_with_caps():
    sch, _ = FeeSchedule.create(name="std", currency="USD", correlation_id=CID)
    sch.add_rule(
        code="FX",
        method="percentage",
        params={"rate": "0.005", "minimum": usd("20.00").to_dict()},
        correlation_id=CID,
    )
    sch.publish(correlation_id=CID)
    assert sch.quote("FX", usd("1000.00")) == usd("20.00")


def test_schedule_no_rules_after_publish():
    sch, _ = FeeSchedule.create(name="std", currency="USD", correlation_id=CID)
    sch.add_rule(
        code="WIRE",
        method="flat",
        params={"amount": usd("25.00").to_dict()},
        correlation_id=CID,
    )
    sch.publish(correlation_id=CID)
    with pytest.raises(FeeDomainError):
        sch.add_rule(
            code="X",
            method="flat",
            params={"amount": usd("1.00").to_dict()},
            correlation_id=CID,
        )


def test_schedule_publish_empty_raises():
    sch, _ = FeeSchedule.create(name="std", currency="USD", correlation_id=CID)
    with pytest.raises(FeeDomainError):
        sch.publish(correlation_id=CID)


def test_schedule_duplicate_rule_raises():
    sch, _ = FeeSchedule.create(name="std", currency="USD", correlation_id=CID)
    sch.add_rule(
        code="WIRE",
        method="flat",
        params={"amount": usd("25.00").to_dict()},
        correlation_id=CID,
    )
    with pytest.raises(FeeDomainError):
        sch.add_rule(
            code="WIRE",
            method="flat",
            params={"amount": usd("5.00").to_dict()},
            correlation_id=CID,
        )


def test_schedule_unknown_method_raises():
    sch, _ = FeeSchedule.create(name="std", currency="USD", correlation_id=CID)
    with pytest.raises(FeeDomainError):
        sch.add_rule(code="X", method="magic", params={}, correlation_id=CID)


def test_schedule_retire():
    sch, _ = FeeSchedule.create(name="std", currency="USD", correlation_id=CID)
    sch.add_rule(
        code="WIRE",
        method="flat",
        params={"amount": usd("25.00").to_dict()},
        correlation_id=CID,
    )
    sch.publish(correlation_id=CID)
    sch.retire(reason="superseded", correlation_id=CID)
    assert sch.state.value == "retired"


# --------------------------------------------------------------------- FeeAssessment


def test_assessment_lifecycle_gated():
    a, _ = FeeAssessment.create(reference="txn-1", currency="USD", correlation_id=CID)
    a.add_charge(code="WIRE", amount=usd("25.00"), correlation_id=CID)
    a.add_charge(code="FX", amount=usd("15.00"), correlation_id=CID)
    a.assess(correlation_id=CID)
    assert a.state.value == "assessed"
    assert a.total == usd("40.00")
    evt = a.propose_charge(runbook_id="RB-FEES-CHARGE-001", correlation_id=CID)
    assert a.state.value == "charge_proposed"
    assert evt.total == {"amount": "40.00", "currency": "USD"}
    a.mark_charged(charge_reference="CHG-1", correlation_id=CID)
    assert a.state.value == "charged"


def test_assessment_assess_empty_raises():
    a, _ = FeeAssessment.create(reference="txn-1", currency="USD", correlation_id=CID)
    with pytest.raises(FeeDomainError):
        a.assess(correlation_id=CID)


def test_assessment_charge_requires_assess():
    a, _ = FeeAssessment.create(reference="txn-1", currency="USD", correlation_id=CID)
    a.add_charge(code="WIRE", amount=usd("25.00"), correlation_id=CID)
    with pytest.raises(FeeDomainError):
        a.propose_charge(runbook_id="RB-FEES-CHARGE-001", correlation_id=CID)


def test_assessment_waive():
    a, _ = FeeAssessment.create(reference="txn-1", currency="USD", correlation_id=CID)
    a.add_charge(code="WIRE", amount=usd("25.00"), correlation_id=CID)
    a.waive(reason="goodwill", correlation_id=CID)
    assert a.state.value == "waived"


def test_assessment_charge_currency_mismatch_raises():
    a, _ = FeeAssessment.create(reference="txn-1", currency="USD", correlation_id=CID)
    with pytest.raises(FeeDomainError):
        a.add_charge(code="X", amount=Money.of("1.00", "EUR"), correlation_id=CID)


# --------------------------------------------------------------------- Rebate


def test_rebate_lifecycle_gated():
    r, _ = Rebate.create(
        assessment_id="a-1",
        amount=usd("40.00"),
        reason="overcharge",
        correlation_id=CID,
    )
    assert r.state.value == "draft"
    r.approve(approver="ops", correlation_id=CID)
    assert r.state.value == "approved"
    evt = r.propose_payout(runbook_id="RB-FEES-REBATE-001", correlation_id=CID)
    assert r.state.value == "payout_proposed"
    assert evt.amount == {"amount": "40.00", "currency": "USD"}
    r.mark_settled(settlement_reference="SET-1", correlation_id=CID)
    assert r.state.value == "settled"


def test_rebate_payout_requires_approval():
    r, _ = Rebate.create(assessment_id="a-1", amount=usd("40.00"), correlation_id=CID)
    with pytest.raises(FeeDomainError):
        r.propose_payout(runbook_id="RB-FEES-REBATE-001", correlation_id=CID)


def test_rebate_negative_amount_raises():
    with pytest.raises(FeeDomainError):
        Rebate.create(assessment_id="a-1", amount=usd("-1.00"), correlation_id=CID)


# --------------------------------------------------------------------- event envelope


def test_envelope_shape_uses_snake_case_payload():
    a, evt = FeeAssessment.create(reference="txn-9", currency="USD", correlation_id=CID)
    env = evt.envelope()
    assert env["eventType"] == "korenet.fees.assessment_created.v1"
    assert env["source"] == "korefees"
    assert env["correlationId"] == CID
    assert env["payload"]["reference"] == "txn-9"
    assert env["payload"]["currency"] == "USD"
