"""Tests for Benjii Prime — the single-authority orchestrator."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import benjii_prime as bp  # noqa: E402
import koreid  # noqa: E402
from benjii_prime import (  # noqa: E402
    AlignmentState,
    BenjiiPrime,
    BenjiiPrimeError,
    Decision,
)

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)
CANON = AlignmentState(alignment_version="v1", model_version="m1", memory_digest="d1")


def _kid(t="AGT", d="BENJII"):
    return koreid.mint(t, d, {"n": os.urandom(4).hex()}, when=FIXED)


def make_prime():
    events = []
    prime = BenjiiPrime(canonical=CANON, event_sink=events.append, clock=lambda: FIXED)
    return prime, events


def test_prime_has_authority_koreid():
    prime, _ = make_prime()
    assert koreid.is_valid(prime.authority_kore_id)
    assert prime.authority_kore_id.startswith("KID-AGT-PRIME-")


def test_register_aligned_instance():
    prime, events = make_prime()
    st = prime.register_instance("b1", _kid(), "v1", "m1", "d1")
    assert st.status == "aligned"
    assert prime.is_aligned("b1")
    assert any(e["eventType"] == "benjii.instance.registered" for e in events)


def test_register_detects_drift():
    prime, _ = make_prime()
    st = prime.register_instance(
        "b2", _kid(), "v1", "m1", "d2"
    )  # memory digest differs
    assert st.status == "drifted"
    assert not prime.is_aligned("b2")
    assert "b2" in [s.instance_id for s in prime.drifted_instances()]


def test_register_enforces_koreid():
    prime, _ = make_prime()
    with pytest.raises(BenjiiPrimeError):
        prime.register_instance("b3", "not-a-koreid", "v1", "m1", "d1")


def test_set_canonical_marks_all_drifted():
    prime, _ = make_prime()
    prime.register_instance("b1", _kid(), "v1", "m1", "d1")
    assert prime.is_aligned("b1")
    prime.set_canonical(AlignmentState("v2", "m2", "d2"))
    assert not prime.is_aligned("b1")  # must re-register to realign


def test_quarantine():
    prime, events = make_prime()
    prime.register_instance("b1", _kid(), "v1", "m1", "d1")
    st = prime.quarantine("b1", "suspected poisoning")
    assert st.status == "quarantined"
    assert not prime.is_aligned("b1")
    with pytest.raises(BenjiiPrimeError):
        prime.quarantine("ghost", "n/a")


def test_ml_deployment_approved():
    prime, events = make_prime()
    dep = {
        "kore_id": _kid("DEP", "MLOPS"),
        "model_version": "gpt-x-1",
        "signature": "sig",
        "approver": "bryan",
    }
    ap = prime.approve_ml_deployment(dep)
    assert ap.approved is True
    assert ap.model_version == "gpt-x-1"
    assert koreid.is_valid(ap.kore_id)
    assert any(e["eventType"] == "benjii.ml.deployment.approved" for e in events)


@pytest.mark.parametrize(
    "missing", ["kore_id", "model_version", "signature", "approver"]
)
def test_ml_deployment_denied_fail_closed(missing):
    prime, _ = make_prime()
    dep = {
        "kore_id": _kid("DEP", "MLOPS"),
        "model_version": "gpt-x-1",
        "signature": "sig",
        "approver": "bryan",
    }
    if missing == "kore_id":
        dep[missing] = "bogus"
    else:
        dep.pop(missing)
    ap = prime.approve_ml_deployment(dep)
    assert ap.approved is False
    assert (
        missing.split("_")[0] in ap.reason
        or "signature" in ap.reason
        or "approver" in ap.reason
        or "KoreID" in ap.reason
        or "kore_id" in ap.reason.lower()
    )


def test_aggregate_decisions_quorum():
    prime, events = make_prime()
    for i in ("a", "b", "c"):
        prime.register_instance(i, _kid(), "v1", "m1", "d1")
    decisions = [
        Decision(
            kore_id=_kid("DEC"), instance_id="a", choice="APPROVE", confidence=0.9
        ),
        Decision(
            kore_id=_kid("DEC"), instance_id="b", choice="APPROVE", confidence=0.8
        ),
        Decision(
            kore_id=_kid("DEC"), instance_id="c", choice="DECLINE", confidence=0.5
        ),
    ]
    agg = prime.aggregate_decisions(decisions, quorum=0.5)
    assert agg.choice == "APPROVE"
    assert koreid.is_valid(agg.kore_id)
    assert set(agg.contributors) == {"a", "b", "c"}
    assert any(e["eventType"] == "benjii.decision.aggregated" for e in events)


def test_aggregate_excludes_drifted():
    prime, _ = make_prime()
    prime.register_instance("a", _kid(), "v1", "m1", "d1")  # aligned
    prime.register_instance("b", _kid(), "v1", "m1", "DRIFT")  # drifted -> no vote
    decisions = [
        Decision(
            kore_id=_kid("DEC"), instance_id="a", choice="APPROVE", confidence=1.0
        ),
        Decision(
            kore_id=_kid("DEC"), instance_id="b", choice="DECLINE", confidence=1.0
        ),
    ]
    agg = prime.aggregate_decisions(decisions, quorum=0.6)
    assert agg.choice == "APPROVE"
    assert list(agg.contributors) == ["a"]  # drifted b excluded


def test_aggregate_no_quorum_raises():
    prime, _ = make_prime()
    for i in ("a", "b"):
        prime.register_instance(i, _kid(), "v1", "m1", "d1")
    decisions = [
        Decision(kore_id=_kid("DEC"), instance_id="a", choice="X", confidence=1.0),
        Decision(kore_id=_kid("DEC"), instance_id="b", choice="Y", confidence=1.0),
    ]
    with pytest.raises(BenjiiPrimeError):
        prime.aggregate_decisions(decisions, quorum=0.75)  # 50/50 tie < 75%


def test_aggregate_enforces_koreid():
    prime, _ = make_prime()
    prime.register_instance("a", _kid(), "v1", "m1", "d1")
    with pytest.raises(BenjiiPrimeError):
        prime.aggregate_decisions(
            [Decision(kore_id="bad", instance_id="a", choice="X")], quorum=0.5
        )


def test_no_event_no_action():
    """If the event sink fails, the authoritative action must fail (fail-closed)."""

    def boom(_event):
        raise RuntimeError("bus down")

    prime = BenjiiPrime(canonical=CANON, event_sink=boom, clock=lambda: FIXED)
    with pytest.raises(BenjiiPrimeError):
        prime.register_instance("a", _kid(), "v1", "m1", "d1")
