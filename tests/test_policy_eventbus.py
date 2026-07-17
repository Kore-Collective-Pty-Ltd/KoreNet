"""Tests for the policy engine (E012) and EventBus backbone (E041 / E089).

Covers services/shared/policy_engine.py and services/shared/event_governance.py.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import event_governance as eg  # noqa: E402
import koreid  # noqa: E402
import policy_engine as pe  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


# ---- policy engine (E012) -------------------------------------------------


def test_deny_by_default_no_bundle():
    engine = pe.PolicyEngine(clock=lambda: FIXED)
    with pytest.raises(pe.PolicyError, match="no active policy bundle"):
        engine.evaluate({"op": "mint"}, "c1")


def test_allow_when_allow_matches():
    engine = pe.PolicyEngine(clock=lambda: FIXED)
    engine.enact([pe.Policy("allow-mint", "allow", {"op": "mint"})])
    d = engine.evaluate({"op": "mint"}, "c1")
    assert d.permitted is True
    assert "allow-mint" in d.matched_allow


def test_deny_overrides_allow():
    engine = pe.PolicyEngine(clock=lambda: FIXED)
    engine.enact(
        [
            pe.Policy("allow-all", "allow", lambda a: True),
            pe.Policy("deny-sanctioned", "deny", {"sanctioned": True}),
        ]
    )
    d = engine.evaluate({"op": "pay", "sanctioned": True}, "c1")
    assert d.permitted is False
    assert "deny-sanctioned" in d.matched_deny


def test_no_match_is_denied():
    engine = pe.PolicyEngine(clock=lambda: FIXED)
    engine.enact([pe.Policy("allow-mint", "allow", {"op": "mint"})])
    d = engine.evaluate({"op": "burn"}, "c1")
    assert d.permitted is False


def test_enforce_raises_on_deny():
    engine = pe.PolicyEngine(clock=lambda: FIXED)
    engine.enact([pe.Policy("allow-mint", "allow", {"op": "mint"})])
    with pytest.raises(pe.PolicyError, match="denied by policy"):
        engine.enforce({"op": "burn"}, "c1")


def test_bundle_versioning_and_lineage():
    engine = pe.PolicyEngine(clock=lambda: FIXED)
    b1 = engine.enact([pe.Policy("p1", "allow", {"op": "x"})])
    b2 = engine.enact([pe.Policy("p2", "allow", {"op": "y"})])
    assert b1.version == 1 and b2.version == 2
    assert b2.kore_id != b1.kore_id


def test_duplicate_policy_ids_rejected():
    engine = pe.PolicyEngine(clock=lambda: FIXED)
    with pytest.raises(pe.PolicyError, match="duplicate"):
        engine.enact([pe.Policy("p", "allow", {}), pe.Policy("p", "deny", {})])


def test_invalid_effect_rejected():
    with pytest.raises(pe.PolicyError, match="effect"):
        pe.Policy("p", "maybe", {})


def test_raising_condition_does_not_match():
    engine = pe.PolicyEngine(clock=lambda: FIXED)

    def _boom(a):
        raise RuntimeError("x")

    engine.enact(
        [
            pe.Policy("allow-all", "allow", lambda a: True),
            pe.Policy("boom", "deny", _boom),
        ]
    )
    d = engine.evaluate({"op": "x"}, "c1")
    assert d.permitted is True  # boom didn't match -> not denied


# ---- event bus (E041 / E089) ----------------------------------------------


def test_publish_requires_envelope():
    bus = eg.EventBus(clock=lambda: FIXED)
    with pytest.raises(eg.EventBusError, match="correlationId"):
        bus.publish("t", "s", {}, correlation_id="", source="svc")
    with pytest.raises(eg.EventBusError, match="source"):
        bus.publish("t", "s", {}, correlation_id="c1", source="")
    with pytest.raises(eg.EventBusError, match="severity"):
        bus.publish("t", "s", {}, correlation_id="c1", severity="NOPE", source="svc")


def test_publish_and_peek():
    bus = eg.EventBus(clock=lambda: FIXED)
    ev = bus.publish(
        "korenet-ai-events",
        "ai.decision",
        {"x": 1},
        correlation_id="c1",
        severity="LOW",
        source="svc",
    )
    assert ev.id.startswith("KID-EVT-EVENTBUS-")
    peeked = bus.peek("korenet-ai-events")
    assert len(peeked) == 1
    assert peeked[0]["correlationId"] == "c1"


def test_error_routing_table():
    bus = eg.EventBus(clock=lambda: FIXED)
    ev = bus.publish_error(
        "settlement",
        "settle.failed",
        {"code": "X"},
        correlation_id="c1",
        source="settler",
    )
    assert ev.topic == "korenet-settlement-errors"
    with pytest.raises(eg.EventBusError, match="unknown error category"):
        bus.publish_error("nope", "s", {}, correlation_id="c1", source="x")


def test_idempotency_exactly_once():
    bus = eg.EventBus(clock=lambda: FIXED)
    a = bus.publish(
        "t", "s", {"n": 1}, correlation_id="c1", source="svc", idempotency_key="k1"
    )
    b = bus.publish(
        "t", "s", {"n": 1}, correlation_id="c1", source="svc", idempotency_key="k1"
    )
    assert a.id == b.id
    assert len(bus.peek("t")) == 1


def test_subscriber_invoked():
    bus = eg.EventBus(clock=lambda: FIXED)
    seen = []
    bus.subscribe("t", lambda e: seen.append(e.correlation_id))
    bus.publish("t", "s", {}, correlation_id="c9", source="svc")
    assert seen == ["c9"]


def test_signer_hook():
    bus = eg.EventBus(signer=lambda b: "sig-" + b.decode()[:6], clock=lambda: FIXED)
    ev = bus.publish("t", "s", {}, correlation_id="c1", source="svc")
    assert ev.signature is not None and ev.signature.startswith("sig-")


def test_peek_lock_complete_removes():
    bus = eg.EventBus(clock=lambda: FIXED)
    bus.publish("t", "s", {}, correlation_id="c1", source="svc")
    recv = bus.receive("t")
    assert recv is not None
    bus.complete(recv["lockToken"])
    assert bus.receive("t") is None  # nothing left


def test_peek_lock_abandon_redelivers():
    bus = eg.EventBus(clock=lambda: FIXED)
    bus.publish("t", "s", {}, correlation_id="c1", source="svc")
    recv = bus.receive("t")
    bus.abandon(recv["lockToken"])
    again = bus.receive("t")
    assert again is not None  # returned to the queue


def test_deadletter_requires_reason():
    bus = eg.EventBus(clock=lambda: FIXED)
    bus.publish("t", "s", {}, correlation_id="c1", source="svc")
    recv = bus.receive("t")
    with pytest.raises(eg.EventBusError, match="reason"):
        bus.deadletter(recv["lockToken"], "")


def test_deadletter_moves_message():
    bus = eg.EventBus(clock=lambda: FIXED)
    bus.publish("t", "s", {}, correlation_id="c1", source="svc")
    recv = bus.receive("t")
    record = bus.deadletter(recv["lockToken"], "schema-violation")
    assert record["deadletterReason"] == "schema-violation"
    assert bus.receive("t") is None
