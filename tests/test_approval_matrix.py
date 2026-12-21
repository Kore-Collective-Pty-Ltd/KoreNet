"""Tests for the Approval Matrix System (Enhancement #25, Rank 6).

Covers services/shared/approval_matrix.py: rule resolution with fail-closed default,
quorum enforcement, separation-of-duties (self-approval + distinct approver + role
eligibility), ordered approvals, single-use approval tokens, expiry, exact-decimal
amounts, and KoreID hash-chain integrity.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import approval_matrix as am  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _matrix() -> am.ApprovalMatrix:
    m = am.ApprovalMatrix()
    m.add_rule(
        am.ApprovalRule(
            rule_id="settlement-large",
            action="proposeRunbook",
            required_roles=("commander", "operator"),
            quorum=2,
            min_amount=Decimal("1000000"),
            risk_tier="*",
        ),
        when=FIXED,
    )
    return m


# -- rule resolution -----------------------------------------------------------


def test_resolve_matches_rule():
    m = _matrix()
    rule = m.resolve("proposeRunbook", amount=Decimal("2000000"))
    assert rule.rule_id == "settlement-large"
    assert rule.quorum == 2


def test_resolve_fail_closed_default_when_no_match():
    m = am.ApprovalMatrix()
    rule = m.resolve("unknownAction", amount=Decimal("5"))
    assert rule.quorum >= 2
    assert rule.sod_distinct is True
    assert rule.rule_id.startswith("default::")


def test_resolve_below_band_uses_default():
    m = _matrix()
    # amount below the rule's min_amount => no match => fail-closed default
    rule = m.resolve("proposeRunbook", amount=Decimal("10"))
    assert rule.rule_id.startswith("default::")


# -- quorum + happy path -------------------------------------------------------


def test_quorum_met_approves_and_issues_token():
    m = _matrix()
    req = m.open_request(
        "proposeRunbook",
        correlation_id="corr-1",
        requester_sub="req@korenet",
        amount=Decimal("2000000"),
        when=FIXED,
    )
    assert (
        m.decide(req.request_id, "cmdr@korenet", "commander", "approve", when=FIXED)
        == "open"
    )
    assert (
        m.decide(req.request_id, "ops@korenet", "operator", "approve", when=FIXED)
        == "approved"
    )
    assert m.is_satisfied(req.request_id)
    token = m.approval_token(req.request_id)
    assert token


def test_quorum_not_met_stays_open():
    m = _matrix()
    req = m.open_request(
        "proposeRunbook",
        correlation_id="corr-2",
        requester_sub="req@korenet",
        amount=Decimal("2000000"),
        when=FIXED,
    )
    assert (
        m.decide(req.request_id, "cmdr@korenet", "commander", "approve", when=FIXED)
        == "open"
    )
    assert not m.is_satisfied(req.request_id)
    with pytest.raises(am.ApprovalError):
        m.approval_token(req.request_id)


# -- separation of duties ------------------------------------------------------


def test_self_approval_forbidden():
    m = _matrix()
    req = m.open_request(
        "proposeRunbook",
        correlation_id="corr-3",
        requester_sub="cmdr@korenet",
        amount=Decimal("2000000"),
        when=FIXED,
    )
    with pytest.raises(am.ApprovalError):
        m.decide(req.request_id, "cmdr@korenet", "commander", "approve", when=FIXED)


def test_distinct_approver_enforced():
    m = _matrix()
    req = m.open_request(
        "proposeRunbook",
        correlation_id="corr-4",
        requester_sub="req@korenet",
        amount=Decimal("2000000"),
        when=FIXED,
    )
    m.decide(req.request_id, "cmdr@korenet", "commander", "approve", when=FIXED)
    with pytest.raises(am.ApprovalError):
        m.decide(req.request_id, "cmdr@korenet", "operator", "approve", when=FIXED)


def test_ineligible_role_rejected():
    m = _matrix()
    req = m.open_request(
        "proposeRunbook",
        correlation_id="corr-5",
        requester_sub="req@korenet",
        amount=Decimal("2000000"),
        when=FIXED,
    )
    with pytest.raises(am.ApprovalError):
        m.decide(req.request_id, "stranger@korenet", "auditor", "approve", when=FIXED)


# -- reject + ordered ----------------------------------------------------------


def test_reject_closes_request():
    m = _matrix()
    req = m.open_request(
        "proposeRunbook",
        correlation_id="corr-6",
        requester_sub="req@korenet",
        amount=Decimal("2000000"),
        when=FIXED,
    )
    assert (
        m.decide(req.request_id, "cmdr@korenet", "commander", "reject", when=FIXED)
        == "rejected"
    )
    with pytest.raises(am.ApprovalError):
        m.decide(req.request_id, "ops@korenet", "operator", "approve", when=FIXED)


def test_ordered_approval_enforces_sequence():
    m = am.ApprovalMatrix()
    m.add_rule(
        am.ApprovalRule(
            rule_id="ordered-rule",
            action="release",
            required_roles=("operator", "commander"),
            quorum=2,
            ordered=True,
        ),
        when=FIXED,
    )
    req = m.open_request(
        "release", correlation_id="corr-7", requester_sub="req@korenet", when=FIXED
    )
    # commander cannot go first when order requires operator first
    with pytest.raises(am.ApprovalError):
        m.decide(req.request_id, "cmdr@korenet", "commander", "approve", when=FIXED)
    assert (
        m.decide(req.request_id, "ops@korenet", "operator", "approve", when=FIXED)
        == "open"
    )
    assert (
        m.decide(req.request_id, "cmdr@korenet", "commander", "approve", when=FIXED)
        == "approved"
    )


# -- expiry --------------------------------------------------------------------


def test_request_expires():
    m = _matrix()
    req = m.open_request(
        "proposeRunbook",
        correlation_id="corr-8",
        requester_sub="req@korenet",
        amount=Decimal("2000000"),
        ttl_seconds=60,
        when=FIXED,
    )
    later = FIXED + timedelta(seconds=120)
    with pytest.raises(am.ApprovalError):
        m.decide(req.request_id, "cmdr@korenet", "commander", "approve", when=later)
    assert m.status(req.request_id)["state"] == "expired"


# -- single-use token ----------------------------------------------------------


def test_token_single_use():
    m = _matrix()
    req = m.open_request(
        "proposeRunbook",
        correlation_id="corr-9",
        requester_sub="req@korenet",
        amount=Decimal("2000000"),
        when=FIXED,
    )
    m.decide(req.request_id, "cmdr@korenet", "commander", "approve", when=FIXED)
    m.decide(req.request_id, "ops@korenet", "operator", "approve", when=FIXED)
    token = m.approval_token(req.request_id)
    assert m.consume_token(req.request_id, token, when=FIXED) is True
    # second consume fails closed
    assert m.consume_token(req.request_id, token, when=FIXED) is False
    # token no longer retrievable after consumption
    with pytest.raises(am.ApprovalError):
        m.approval_token(req.request_id)


def test_consume_wrong_token_fails():
    m = _matrix()
    req = m.open_request(
        "proposeRunbook",
        correlation_id="corr-10",
        requester_sub="req@korenet",
        amount=Decimal("2000000"),
        when=FIXED,
    )
    m.decide(req.request_id, "cmdr@korenet", "commander", "approve", when=FIXED)
    m.decide(req.request_id, "ops@korenet", "operator", "approve", when=FIXED)
    assert m.consume_token(req.request_id, "not-the-token", when=FIXED) is False


# -- audit chain ---------------------------------------------------------------


def test_chain_verifies():
    m = _matrix()
    req = m.open_request(
        "proposeRunbook",
        correlation_id="corr-11",
        requester_sub="req@korenet",
        amount=Decimal("2000000"),
        when=FIXED,
    )
    m.decide(req.request_id, "cmdr@korenet", "commander", "approve", when=FIXED)
    m.decide(req.request_id, "ops@korenet", "operator", "approve", when=FIXED)
    assert m.verify_chain() is True
    assert len(m.audit_log()) >= 4


def test_unknown_request_raises():
    m = am.ApprovalMatrix()
    with pytest.raises(am.ApprovalError):
        m.status("nope")
