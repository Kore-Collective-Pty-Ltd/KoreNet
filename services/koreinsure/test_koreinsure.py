"""KoreInsure domain aggregates — event-sourced tests (no stubs)."""

from __future__ import annotations

from datetime import date

import pytest

from domain import (
    Claim,
    ClaimState,
    InsureError,
    Policy,
    PolicyState,
    RatingTable,
    TableState,
)
from money import Money

CID = "test-corr-id"
EFF = date(2026, 1, 1)
EXP = date(2027, 1, 1)


# --------------------------------------------------------------- Policy


def _quote(**over):
    kw = dict(
        insured="Acme Corp",
        product="property",
        sum_insured=Money.of("1000000.00", "USD"),
        base_rate="0.015",
        effective_date=EFF,
        expiry_date=EXP,
        correlation_id=CID,
    )
    kw.update(over)
    return Policy.quote(**kw)


def test_quote_computes_premium():
    pol, evt = _quote()
    assert pol.state == PolicyState.QUOTED
    assert pol.premium == Money.of("15000.00", "USD")
    assert evt.event_type == "korenet.insure.policy_quoted.v1"


def test_quote_with_factors_and_min():
    pol, _ = _quote(factors=["1.2"], minimum_premium=Money.of("20000.00", "USD"))
    # 15000 * 1.2 = 18000 -> floored to 20000
    assert pol.premium == Money.of("20000.00", "USD")


def test_quote_bad_product():
    with pytest.raises(InsureError):
        _quote(product="crypto-cover")


def test_quote_bad_dates():
    with pytest.raises(InsureError):
        _quote(effective_date=EXP, expiry_date=EFF)


def test_policy_lifecycle_bind_activate_expire():
    pol, e0 = _quote()
    e1 = pol.bind(correlation_id=CID)
    e2 = pol.activate(correlation_id=CID)
    assert pol.state == PolicyState.ACTIVE
    e3 = pol.expire(correlation_id=CID)
    assert pol.state == PolicyState.EXPIRED
    rebuilt = Policy.rehydrate(pol.aggregate_id, [e0, e1, e2, e3])
    assert rebuilt.snapshot() == pol.snapshot()


def test_cancel_proposes_prorata_refund_gated():
    pol, _ = _quote(sum_insured=Money.of("2433333.33", "USD"), base_rate="0.015")
    pol.bind(correlation_id=CID)
    pol.activate(correlation_id=CID)
    # premium = 2,433,333.33 * 0.015 = 36,500.00 (rounded); refund at mid-term
    evt = pol.cancel(
        reason="insured request",
        as_of=date(2026, 7, 2),
        runbook_id="RB-INSURE-REFUND-001",
        correlation_id=CID,
    )
    assert pol.state == PolicyState.CANCELLED
    assert evt.runbook_id == "RB-INSURE-REFUND-001"
    # refund is a proposal, present and positive
    assert Money.from_dict(evt.proposed_refund).is_positive


def test_cannot_activate_unbound():
    pol, _ = _quote()
    with pytest.raises(InsureError):
        pol.activate(correlation_id=CID)


def test_lapse_only_active():
    pol, _ = _quote()
    pol.bind(correlation_id=CID)
    with pytest.raises(InsureError):
        pol.lapse(reason="nonpayment", correlation_id=CID)


# --------------------------------------------------------------- Claim


def _report(**over):
    kw = dict(
        policy_id="pol-1", loss_amount=Money.of("50000.00", "USD"), correlation_id=CID
    )
    kw.update(over)
    return Claim.report(**kw)


def test_claim_lifecycle_to_payout_proposed():
    claim, e0 = _report()
    e1 = claim.set_reserve(reserve=Money.of("50000.00", "USD"), correlation_id=CID)
    e2 = claim.review(correlation_id=CID)
    e3 = claim.propose_payout(
        approved_amount=Money.of("45000.00", "USD"),
        runbook_id="RB-INSURE-PAYOUT-001",
        correlation_id=CID,
    )
    assert claim.state == ClaimState.PAYOUT_PROPOSED
    e4 = claim.close(reason="paid", correlation_id=CID)
    assert claim.state == ClaimState.CLOSED
    rebuilt = Claim.rehydrate(claim.aggregate_id, [e0, e1, e2, e3, e4])
    assert rebuilt.snapshot() == claim.snapshot()


def test_claim_report_requires_positive_loss():
    with pytest.raises(InsureError):
        _report(loss_amount=Money.zero("USD"))


def test_payout_cannot_exceed_loss():
    claim, _ = _report()
    claim.review(correlation_id=CID)
    with pytest.raises(InsureError):
        claim.propose_payout(
            approved_amount=Money.of("50000.01", "USD"),
            runbook_id="RB",
            correlation_id=CID,
        )


def test_payout_only_under_review():
    claim, _ = _report()
    with pytest.raises(InsureError):
        claim.propose_payout(
            approved_amount=Money.of("100.00", "USD"),
            runbook_id="RB",
            correlation_id=CID,
        )


def test_deny_then_close():
    claim, _ = _report()
    claim.review(correlation_id=CID)
    claim.deny(reason="not covered", correlation_id=CID)
    assert claim.state == ClaimState.DENIED
    claim.close(reason="closed", correlation_id=CID)
    assert claim.state == ClaimState.CLOSED


def test_reserve_currency_must_match():
    claim, _ = _report()
    with pytest.raises(InsureError):
        claim.set_reserve(reserve=Money.of("1.00", "EUR"), correlation_id=CID)


# --------------------------------------------------------------- RatingTable


def test_rating_table_lifecycle_and_lookup():
    t, e0 = RatingTable.create(
        name="Property 2026", product="property", correlation_id=CID
    )
    e1 = t.add_rate(peril="fire", base_rate="0.012", correlation_id=CID)
    e2 = t.add_rate(peril="flood", base_rate="0.025", correlation_id=CID)
    e3 = t.publish(correlation_id=CID)
    assert t.state == TableState.PUBLISHED
    assert str(t.rate_for("FIRE")) == "0.012"
    rebuilt = RatingTable.rehydrate(t.aggregate_id, [e0, e1, e2, e3])
    assert rebuilt.snapshot() == t.snapshot()


def test_rating_publish_requires_rates():
    t, _ = RatingTable.create(name="Empty", product="marine", correlation_id=CID)
    with pytest.raises(InsureError):
        t.publish(correlation_id=CID)


def test_rating_rate_only_in_draft():
    t, _ = RatingTable.create(name="T", product="property", correlation_id=CID)
    t.add_rate(peril="fire", base_rate="0.01", correlation_id=CID)
    t.publish(correlation_id=CID)
    with pytest.raises(InsureError):
        t.add_rate(peril="flood", base_rate="0.02", correlation_id=CID)


def test_envelope_shape():
    _, evt = _quote()
    env = evt.envelope()
    assert env["eventType"] == "korenet.insure.policy_quoted.v1"
    assert env["source"] == "koreinsure"
    assert env["payload"]["premium"] == {"amount": "15000.00", "currency": "USD"}
