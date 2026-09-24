"""Tests for the SoD execution guard (gap Action #4).

Covers services/shared/execution_guard.py: binding the Approval Matrix single-use
token to the point of execution, fail-closed on every mismatch, single-use
enforcement, action/amount/correlation binding, and evidence emission.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import approval_matrix as am  # noqa: E402
import audit_evidence as ae  # noqa: E402
import event_governance as eg  # noqa: E402
import execution_guard as xg  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)

ACTION = "TRANSFER_EXECUTE"
CORR = "corr-xfer-1"
AMOUNT = Decimal("1000000")


def _approved_matrix():
    """Build a matrix with a fully-approved, SoD-satisfied request; return
    (matrix, request_id, token)."""
    m = am.ApprovalMatrix()
    m.add_rule(
        am.ApprovalRule(
            rule_id="xfer-highvalue",
            action=ACTION,
            required_roles=("commander", "compliance"),
            quorum=2,
            min_amount=Decimal("100000"),
        ),
        when=FIXED,
    )
    req = m.open_request(
        ACTION,
        correlation_id=CORR,
        requester_sub="requester-1",
        amount=AMOUNT,
        risk_tier="high",
        when=FIXED,
    )
    m.decide(req.request_id, "approver-a", "commander", "approve", when=FIXED)
    m.decide(req.request_id, "approver-b", "compliance", "approve", when=FIXED)
    assert m.is_satisfied(req.request_id)
    token = m.approval_token(req.request_id)
    return m, req.request_id, token


def _guard(m, *, audit=None, bus=None):
    return xg.ExecutionGuard(m, audit=audit, bus=bus, clock=lambda: FIXED)


# ---- happy path -----------------------------------------------------------


def test_authorize_consumes_token_and_permits_once():
    m, rid, token = _approved_matrix()
    guard = _guard(m)
    auth = guard.authorize(
        ACTION,
        request_id=rid,
        token=token,
        correlation_id=CORR,
        actor="operator-1",
        amount=AMOUNT,
    )
    assert auth.action == ACTION
    assert auth.amount == AMOUNT
    # token is now single-use consumed -> a second authorize is refused
    assert m.status(rid)["consumed"] is True
    with pytest.raises(xg.ExecutionDenied, match="already consumed"):
        guard.authorize(
            ACTION,
            request_id=rid,
            token=token,
            correlation_id=CORR,
            actor="operator-1",
            amount=AMOUNT,
        )


def test_guard_runs_side_effect_only_after_authorization():
    m, rid, token = _approved_matrix()
    guard = _guard(m)
    calls = []
    result = guard.guard(
        ACTION,
        lambda: (calls.append("ran") or "OK"),
        request_id=rid,
        token=token,
        correlation_id=CORR,
        actor="operator-1",
        amount=AMOUNT,
    )
    assert result == "OK"
    assert calls == ["ran"]


# ---- fail-closed: the side effect must NOT run --------------------------


def test_guard_denies_and_never_runs_side_effect_without_approval():
    m = am.ApprovalMatrix()  # nothing approved
    guard = _guard(m)
    calls = []
    with pytest.raises(xg.ExecutionDenied):
        guard.guard(
            ACTION,
            lambda: calls.append("ran"),
            request_id="KID-APR-APPROVAL-20260704-deadbeef",
            token="bogus",
            correlation_id=CORR,
            actor="operator-1",
            amount=AMOUNT,
        )
    assert calls == []  # side effect never executed


def test_wrong_action_rejected():
    m, rid, token = _approved_matrix()
    guard = _guard(m)
    with pytest.raises(xg.ExecutionDenied, match="action mismatch"):
        guard.authorize(
            "SOME_OTHER_ACTION",
            request_id=rid,
            token=token,
            correlation_id=CORR,
            actor="operator-1",
            amount=AMOUNT,
        )
    # token NOT consumed on a rejected authorize -> legit call still works
    assert m.status(rid)["consumed"] is False


def test_amount_mismatch_rejected():
    m, rid, token = _approved_matrix()
    guard = _guard(m)
    with pytest.raises(xg.ExecutionDenied, match="amount mismatch"):
        guard.authorize(
            ACTION,
            request_id=rid,
            token=token,
            correlation_id=CORR,
            actor="operator-1",
            amount=Decimal("999999999"),  # cannot escalate a small approval
        )
    assert m.status(rid)["consumed"] is False


def test_correlation_mismatch_rejected():
    m, rid, token = _approved_matrix()
    guard = _guard(m)
    with pytest.raises(xg.ExecutionDenied, match="correlationId"):
        guard.authorize(
            ACTION,
            request_id=rid,
            token=token,
            correlation_id="different-corr",
            actor="operator-1",
            amount=AMOUNT,
        )


def test_bad_token_rejected():
    m, rid, _token = _approved_matrix()
    guard = _guard(m)
    with pytest.raises(xg.ExecutionDenied):
        guard.authorize(
            ACTION,
            request_id=rid,
            token="not-the-real-token",
            correlation_id=CORR,
            actor="operator-1",
            amount=AMOUNT,
        )


def test_missing_token_rejected():
    m, rid, _token = _approved_matrix()
    guard = _guard(m)
    with pytest.raises(xg.ExecutionDenied, match="approval token is required"):
        guard.authorize(
            ACTION,
            request_id=rid,
            token="",
            correlation_id=CORR,
            actor="operator-1",
            amount=AMOUNT,
        )


def test_unapproved_request_rejected():
    # quorum not reached -> no token, not approved
    m = am.ApprovalMatrix()
    m.add_rule(
        am.ApprovalRule(
            rule_id="r",
            action=ACTION,
            required_roles=("commander", "compliance"),
            quorum=2,
        ),
        when=FIXED,
    )
    req = m.open_request(ACTION, correlation_id=CORR, requester_sub="req-1", when=FIXED)
    m.decide(req.request_id, "approver-a", "commander", "approve", when=FIXED)
    guard = _guard(m)
    with pytest.raises(xg.ExecutionDenied, match="not approved"):
        guard.authorize(
            ACTION,
            request_id=req.request_id,
            token="anything",
            correlation_id=CORR,
            actor="operator-1",
            amount=Decimal("0"),
        )


# ---- evidence emission ----------------------------------------------------


def test_authorization_writes_audit_and_emits_causal_event():
    m, rid, token = _approved_matrix()
    audit = ae.AuditStore(clock=lambda: FIXED)
    bus = eg.EventBus(clock=lambda: FIXED)
    guard = _guard(m, audit=audit, bus=bus)
    auth = guard.authorize(
        ACTION,
        request_id=rid,
        token=token,
        correlation_id=CORR,
        actor="operator-1",
        amount=AMOUNT,
    )
    # an append-only audit record proves the authorization
    recs = audit.records(CORR)
    assert any(r["category"] == "execution.authorized" for r in recs)
    assert auth.audit_id is not None
    # a governance event was emitted on the causal ledger
    published = bus.peek("korenet-governance-events")
    assert len(published) == 1
    assert published[0]["subject"] == "execution.authorized"
    assert published[0]["correlationId"] == CORR
    assert auth.event_id == published[0]["id"]
    assert bus.verify_causal_integrity() is True
