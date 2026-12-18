"""Tests for the KoreCollect domain — aggregates, transitions, propose-only."""

from __future__ import annotations

import pytest
from domain import (
    CollectError,
    CollectionCase,
    DunningNotice,
    PaymentPlan,
)
from money import Money

CID = "test-correlation"


def usd(x: str) -> Money:
    return Money.of(x, "USD")


# --------------------------------------------------------------------- CollectionCase


def test_case_open_sets_bucket_and_stage():
    c, _ = CollectionCase.open(
        debtor="ACME",
        currency="USD",
        amount=usd("1000.00"),
        days_past_due=45,
        correlation_id=CID,
    )
    assert c.state.value == "open"
    assert c.outstanding == usd("1000.00")
    ag = c.aging()
    assert ag["bucket"] == "31_60"
    assert ag["stage"] == "SECOND_NOTICE"


def test_case_escalate():
    c, _ = CollectionCase.open(
        debtor="ACME",
        currency="USD",
        amount=usd("1000.00"),
        days_past_due=0,
        correlation_id=CID,
    )
    assert c.stage == "NONE"
    c.escalate(correlation_id=CID)
    assert c.stage == "REMINDER"
    assert c.state.value == "in_dunning"


def test_case_payment_reduces_outstanding_and_resolves():
    c, _ = CollectionCase.open(
        debtor="ACME",
        currency="USD",
        amount=usd("100.00"),
        days_past_due=10,
        correlation_id=CID,
    )
    c.record_payment(amount=usd("40.00"), correlation_id=CID)
    assert c.outstanding == usd("60.00")
    c.record_payment(amount=usd("60.00"), correlation_id=CID)
    assert c.outstanding == usd("0.00")
    assert c.state.value == "resolved"


def test_case_payment_exceeds_outstanding_raises():
    c, _ = CollectionCase.open(
        debtor="ACME",
        currency="USD",
        amount=usd("100.00"),
        days_past_due=10,
        correlation_id=CID,
    )
    with pytest.raises(CollectError):
        c.record_payment(amount=usd("200.00"), correlation_id=CID)


def test_case_writeoff_gated():
    c, _ = CollectionCase.open(
        debtor="ACME",
        currency="USD",
        amount=usd("1000.00"),
        days_past_due=100,
        correlation_id=CID,
    )
    evt = c.propose_writeoff(runbook_id="RB-COLLECT-WRITEOFF-001", correlation_id=CID)
    assert c.state.value == "writeoff_proposed"
    assert evt.outstanding == {"amount": "1000.00", "currency": "USD"}
    c.write_off(reference="WO-1", correlation_id=CID)
    assert c.state.value == "written_off"


def test_case_writeoff_requires_proposal():
    c, _ = CollectionCase.open(
        debtor="ACME",
        currency="USD",
        amount=usd("1000.00"),
        days_past_due=100,
        correlation_id=CID,
    )
    with pytest.raises(CollectError):
        c.write_off(reference="WO-1", correlation_id=CID)


def test_case_rehydrate_matches():
    c, e0 = CollectionCase.open(
        debtor="ACME",
        currency="USD",
        amount=usd("1000.00"),
        days_past_due=45,
        correlation_id=CID,
    )
    e1 = c.record_payment(amount=usd("100.00"), correlation_id=CID)
    rebuilt = CollectionCase.rehydrate(c.aggregate_id, [e0, e1])
    assert rebuilt.snapshot() == c.snapshot()


# --------------------------------------------------------------------- PaymentPlan


def test_plan_full_lifecycle():
    p, _ = PaymentPlan.create(
        case_id="case-1",
        principal=usd("100.00"),
        installment_count=4,
        correlation_id=CID,
    )
    assert p.state.value == "draft"
    p.activate(correlation_id=CID)
    for _ in range(4):
        p.record_installment(amount=usd("25.00"), correlation_id=CID)
    assert p.state.value == "completed"
    assert p.remaining == usd("0.00")


def test_plan_installment_must_match_schedule():
    p, _ = PaymentPlan.create(
        case_id="case-1",
        principal=usd("100.00"),
        installment_count=4,
        correlation_id=CID,
    )
    p.activate(correlation_id=CID)
    with pytest.raises(CollectError):
        p.record_installment(amount=usd("30.00"), correlation_id=CID)


def test_plan_default():
    p, _ = PaymentPlan.create(
        case_id="case-1",
        principal=usd("100.00"),
        installment_count=4,
        correlation_id=CID,
    )
    p.activate(correlation_id=CID)
    p.mark_default(reason="missed", correlation_id=CID)
    assert p.state.value == "defaulted"


def test_plan_record_before_activate_raises():
    p, _ = PaymentPlan.create(
        case_id="case-1",
        principal=usd("100.00"),
        installment_count=4,
        correlation_id=CID,
    )
    with pytest.raises(CollectError):
        p.record_installment(amount=usd("25.00"), correlation_id=CID)


def test_plan_uneven_split_final_carries_remainder():
    p, _ = PaymentPlan.create(
        case_id="case-1",
        principal=usd("100.00"),
        installment_count=3,
        correlation_id=CID,
    )
    p.activate(correlation_id=CID)
    p.record_installment(amount=usd("33.33"), correlation_id=CID)
    p.record_installment(amount=usd("33.33"), correlation_id=CID)
    p.record_installment(amount=usd("33.34"), correlation_id=CID)
    assert p.state.value == "completed"


# --------------------------------------------------------------------- DunningNotice


def test_notice_lifecycle_gated():
    n, _ = DunningNotice.draft(
        case_id="case-1",
        stage="FIRST_NOTICE",
        amount_due=usd("1000.00"),
        channel="EMAIL",
        correlation_id=CID,
    )
    assert n.state.value == "draft"
    n.approve(approver="ops", correlation_id=CID)
    assert n.state.value == "approved"
    evt = n.propose_dispatch(runbook_id="RB-COLLECT-DISPATCH-001", correlation_id=CID)
    assert n.state.value == "dispatch_proposed"
    assert evt.runbook_id == "RB-COLLECT-DISPATCH-001"
    n.mark_sent(reference="MSG-1", correlation_id=CID)
    assert n.state.value == "sent"


def test_notice_dispatch_requires_approval():
    n, _ = DunningNotice.draft(
        case_id="case-1",
        stage="FIRST_NOTICE",
        amount_due=usd("1000.00"),
        correlation_id=CID,
    )
    with pytest.raises(CollectError):
        n.propose_dispatch(runbook_id="RB-COLLECT-DISPATCH-001", correlation_id=CID)


def test_notice_bad_channel_raises():
    with pytest.raises(CollectError):
        DunningNotice.draft(
            case_id="case-1",
            stage="FIRST_NOTICE",
            amount_due=usd("1.00"),
            channel="CARRIER_PIGEON",
            correlation_id=CID,
        )


# --------------------------------------------------------------------- event envelope


def test_envelope_shape_uses_snake_case_payload():
    c, evt = CollectionCase.open(
        debtor="ACME-9",
        currency="USD",
        amount=usd("1000.00"),
        days_past_due=45,
        correlation_id=CID,
    )
    env = evt.envelope()
    assert env["eventType"] == "korenet.collect.case_opened.v1"
    assert env["source"] == "korecollect"
    assert env["correlationId"] == CID
    assert env["payload"]["debtor"] == "ACME-9"
    assert env["payload"]["days_past_due"] == 45
    assert env["payload"]["original_amount"] == {"amount": "1000.00", "currency": "USD"}
