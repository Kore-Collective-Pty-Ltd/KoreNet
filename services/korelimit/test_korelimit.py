"""Tests for the KoreLimit domain — aggregates, transitions, propose-only."""

from __future__ import annotations

import pytest
from domain import (
    BreachEvent,
    CreditLimit,
    LimitDomainError,
    LimitOverride,
)
from money import Money

CID = "test-correlation"


def usd(x: str) -> Money:
    return Money.of(x, "USD")


def _limit(hard: bool = True) -> CreditLimit:
    cl, _ = CreditLimit.create(
        counterparty="ACME",
        currency="USD",
        limit=usd("1000.00"),
        soft_pct="80",
        hard_enforced=hard,
        correlation_id=CID,
    )
    return cl


# --------------------------------------------------------------------- CreditLimit


def test_limit_create_defaults_zero_used():
    cl = _limit()
    assert cl.state.value == "active"
    assert cl.used == usd("0.00")
    assert cl.classify()["status"] == "OK"


def test_draw_and_repay():
    cl = _limit()
    cl.draw(amount=usd("300.00"), correlation_id=CID)
    assert cl.used == usd("300.00")
    cl.repay(amount=usd("100.00"), correlation_id=CID)
    assert cl.used == usd("200.00")


def test_draw_soft_breach_warns_but_records():
    cl = _limit()
    evt = cl.draw(amount=usd("850.00"), correlation_id=CID)
    assert evt.decision == "APPROVE_WITH_WARNING"
    assert evt.status == "SOFT_BREACH"
    assert cl.used == usd("850.00")


def test_draw_hard_breach_declined_fail_closed():
    cl = _limit(hard=True)
    with pytest.raises(LimitDomainError):
        cl.draw(amount=usd("1100.00"), correlation_id=CID)
    # utilisation unchanged after a declined draw
    assert cl.used == usd("0.00")


def test_draw_hard_breach_allowed_when_not_enforced():
    cl = _limit(hard=False)
    evt = cl.draw(amount=usd("1100.00"), correlation_id=CID)
    assert evt.status == "HARD_BREACH"
    assert cl.used == usd("1100.00")


def test_repay_exceeds_used_raises():
    cl = _limit()
    cl.draw(amount=usd("100.00"), correlation_id=CID)
    with pytest.raises(LimitDomainError):
        cl.repay(amount=usd("500.00"), correlation_id=CID)


def test_close_requires_zero_used():
    cl = _limit()
    cl.draw(amount=usd("100.00"), correlation_id=CID)
    with pytest.raises(LimitDomainError):
        cl.close(correlation_id=CID)
    cl.repay(amount=usd("100.00"), correlation_id=CID)
    cl.close(correlation_id=CID)
    assert cl.state.value == "closed"


def test_suspend_blocks_draw():
    cl = _limit()
    cl.suspend(reason="review", correlation_id=CID)
    with pytest.raises(LimitDomainError):
        cl.draw(amount=usd("1.00"), correlation_id=CID)
    cl.reactivate(correlation_id=CID)
    cl.draw(amount=usd("1.00"), correlation_id=CID)
    assert cl.used == usd("1.00")


def test_limit_rehydrate_matches():
    cl = _limit()
    e_created = CreditLimit.create(
        counterparty="ACME",
        currency="USD",
        limit=usd("1000.00"),
        soft_pct="80",
        hard_enforced=True,
        correlation_id=CID,
        aggregate_id=cl.aggregate_id,
    )[1]
    e_draw = cl.draw(amount=usd("300.00"), correlation_id=CID)
    rebuilt = CreditLimit.rehydrate(cl.aggregate_id, [e_created, e_draw])
    assert rebuilt.snapshot() == cl.snapshot()


# --------------------------------------------------------------------- LimitOverride


def test_override_lifecycle_gated():
    o, _ = LimitOverride.request(
        limit_id="lim-1",
        amount=usd("200.00"),
        reason="board-approved facility",
        correlation_id=CID,
    )
    assert o.state.value == "requested"
    evt = o.propose_approval(runbook_id="RB-LIMIT-OVERRIDE-001", correlation_id=CID)
    assert o.state.value == "approval_proposed"
    assert evt.amount == {"amount": "200.00", "currency": "USD"}
    o.approve(approver="cro", correlation_id=CID)
    assert o.state.value == "approved"


def test_override_approve_requires_proposal():
    o, _ = LimitOverride.request(
        limit_id="lim-1", amount=usd("200.00"), reason="x", correlation_id=CID
    )
    with pytest.raises(LimitDomainError):
        o.approve(approver="cro", correlation_id=CID)


def test_override_requires_reason():
    with pytest.raises(LimitDomainError):
        LimitOverride.request(
            limit_id="lim-1", amount=usd("200.00"), reason="", correlation_id=CID
        )


def test_override_reject():
    o, _ = LimitOverride.request(
        limit_id="lim-1", amount=usd("200.00"), reason="x", correlation_id=CID
    )
    o.reject(reason="insufficient justification", correlation_id=CID)
    assert o.state.value == "rejected"


# --------------------------------------------------------------------- BreachEvent


def test_breach_lifecycle_gated():
    b, _ = BreachEvent.open(
        limit_id="lim-1",
        breach_type="HARD_BREACH",
        exposure=usd("1100.00"),
        correlation_id=CID,
    )
    assert b.state.value == "open"
    b.acknowledge(acknowledged_by="ops", correlation_id=CID)
    assert b.state.value == "acknowledged"
    evt = b.propose_remediation(runbook_id="RB-LIMIT-REMEDIATE-001", correlation_id=CID)
    assert b.state.value == "remediation_proposed"
    assert evt.runbook_id == "RB-LIMIT-REMEDIATE-001"
    b.resolve(resolution_reference="REM-1", correlation_id=CID)
    assert b.state.value == "resolved"


def test_breach_remediation_requires_ack():
    b, _ = BreachEvent.open(
        limit_id="lim-1",
        breach_type="HARD_BREACH",
        exposure=usd("1100.00"),
        correlation_id=CID,
    )
    with pytest.raises(LimitDomainError):
        b.propose_remediation(runbook_id="RB-LIMIT-REMEDIATE-001", correlation_id=CID)


def test_breach_bad_type_raises():
    with pytest.raises(LimitDomainError):
        BreachEvent.open(
            limit_id="lim-1",
            breach_type="MELTDOWN",
            exposure=usd("1100.00"),
            correlation_id=CID,
        )


# --------------------------------------------------------------------- event envelope


def test_envelope_shape_uses_snake_case_payload():
    cl, evt = CreditLimit.create(
        counterparty="ACME-9",
        currency="USD",
        limit=usd("1000.00"),
        soft_pct="80",
        hard_enforced=True,
        correlation_id=CID,
    )
    env = evt.envelope()
    assert env["eventType"] == "korenet.limit.limit_created.v1"
    assert env["source"] == "korelimit"
    assert env["correlationId"] == CID
    assert env["payload"]["counterparty"] == "ACME-9"
    assert env["payload"]["limit"] == {"amount": "1000.00", "currency": "USD"}
    assert env["payload"]["hard_enforced"] is True
