"""Tests for Phase-1 remainder: event-sourcing (#38), parallel planner (#6),
drift-proof reconciliation (#27).

Run:
    python -m pytest tests/test_sovereign_settlement_core.py -q
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    DriftProofEngine,
    DriftProofError,
    EventLog,
    EventSourcingError,
    LayerSnapshot,
    OperationEnvelope,
    ParallelSettlementPlanner,
    SettlementPlanError,
    SettlementSegment,
)


# ── event sourcing (#38) ────────────────────────────────────────────────
def _log_with_events() -> EventLog:
    log = EventLog()
    u = OperationEnvelope.new_uetr()
    log.append("ACCOUNT_VALIDATED", uetr=u, correlation_id="c1", payload={"acct": "A"})
    log.append("SETTLEMENT_POSTED", uetr=u, correlation_id="c1", payload={"amt": 100})
    log.append("LEDGER_POSTED", uetr=u, correlation_id="c1", payload={"amt": 100})
    return log


def test_event_chain_verifies():
    assert _log_with_events().verify_chain() is True


def test_event_chain_genesis_prev_hash():
    log = _log_with_events()
    assert log.events()[0].prev_hash == "GENESIS-07"
    assert log.events()[1].prev_hash == log.events()[0].event_hash


def test_event_append_requires_correlation_id():
    log = EventLog()
    with pytest.raises(EventSourcingError):
        log.append("X", uetr=OperationEnvelope.new_uetr(), correlation_id="")


def test_event_append_rejects_bad_uetr():
    log = EventLog()
    with pytest.raises(EventSourcingError):
        log.append("X", uetr="bad-uetr", correlation_id="c")


def test_replay_folds_deterministically():
    log = _log_with_events()

    def reducer(state, ev):
        state = dict(state)
        state.setdefault("events", 0)
        state["events"] += 1
        if ev.event_type == "SETTLEMENT_POSTED":
            state["settled"] = ev.payload["amt"]
        return state

    result = log.replay(reducer, {})
    assert result["events"] == 3 and result["settled"] == 100


def test_tamper_detection_fails_replay():
    log = _log_with_events()
    # Mutate a frozen event's payload in place via object.__setattr__ to simulate
    # storage tampering (frozen dataclass), then confirm the chain rejects it.
    ev = log.events()[1]
    object.__setattr__(ev, "payload", {"amt": 999999})
    log._events[1] = ev  # noqa: SLF001 (test reaches in deliberately)
    assert log.verify_chain() is False
    with pytest.raises(EventSourcingError):
        log.replay(lambda s, e: s, None)


def test_divergence_detects_mismatch():
    log = _log_with_events()
    count = log.replay(lambda s, e: s + 1, 0)
    assert count == 3
    assert log.divergence(lambda s, e: s + 1, 0, 3) is None
    div = log.divergence(lambda s, e: s + 1, 0, 99)
    assert div is not None and div["replayed"] == 3


# ── parallel planner (#6) ───────────────────────────────────────────────
def test_planner_parallelizes_non_conflicting():
    planner = ParallelSettlementPlanner()
    segs = [
        SettlementSegment("s1", writes=frozenset({"acctA"})),
        SettlementSegment("s2", writes=frozenset({"acctB"})),
        SettlementSegment("s3", writes=frozenset({"acctC"})),
    ]
    plan = planner.plan(segs)
    assert len(plan) == 1 and len(plan[0]) == 3  # all parallel


def test_planner_serializes_write_write_conflict():
    planner = ParallelSettlementPlanner()
    segs = [
        SettlementSegment("s1", writes=frozenset({"acctA"})),
        SettlementSegment("s2", writes=frozenset({"acctA"})),
    ]
    plan = planner.plan(segs)
    assert len(plan) == 2  # must serialize


def test_planner_detects_write_read_hazard():
    planner = ParallelSettlementPlanner()
    segs = [
        SettlementSegment("w", writes=frozenset({"acctA"})),
        SettlementSegment("r", reads=frozenset({"acctA"})),
    ]
    assert planner.detect_conflicts(segs) == [("r", "w")]
    assert planner.max_parallelism(segs) == 1


def test_planner_read_read_is_parallel():
    planner = ParallelSettlementPlanner()
    segs = [
        SettlementSegment("r1", reads=frozenset({"acctA"})),
        SettlementSegment("r2", reads=frozenset({"acctA"})),
    ]
    assert len(planner.plan(segs)) == 1


def test_planner_rejects_duplicate_ids():
    planner = ParallelSettlementPlanner()
    segs = [
        SettlementSegment("s1", writes=frozenset({"a"})),
        SettlementSegment("s1", writes=frozenset({"b"})),
    ]
    with pytest.raises(SettlementPlanError):
        planner.plan(segs)


def test_segment_rejects_empty_resources():
    with pytest.raises(SettlementPlanError):
        SettlementSegment("noop")


def test_segment_lock_order_is_sorted():
    seg = SettlementSegment("s", reads=frozenset({"z", "a"}), writes=frozenset({"m"}))
    assert seg.lock_order() == ["a", "m", "z"]


# ── drift-proof reconciliation (#27) ────────────────────────────────────
def test_drift_zero_when_layers_match():
    eng = DriftProofEngine()
    a = LayerSnapshot("settlement", "ZAR", {"acctA": 100, "acctB": 200})
    b = LayerSnapshot("ledger", "ZAR", {"acctA": 100, "acctB": 200})
    report = eng.diff_layers(a, b)
    assert report.reconciled and report.drift_score == 0


def test_drift_score_and_diffs():
    eng = DriftProofEngine()
    a = LayerSnapshot("settlement", "ZAR", {"acctA": 100, "acctB": 200})
    b = LayerSnapshot("ledger", "ZAR", {"acctA": 90, "acctB": 200})
    report = eng.diff_layers(a, b)
    assert report.drift_score == 10 and len(report.diffs) == 1
    assert report.diffs[0].account == "acctA" and report.diffs[0].delta == 10


def test_diff_rejects_currency_mismatch():
    eng = DriftProofEngine()
    with pytest.raises(DriftProofError):
        eng.diff_layers(
            LayerSnapshot("s", "ZAR", {"a": 1}), LayerSnapshot("l", "USD", {"a": 1})
        )


def test_conservation_proof():
    eng = DriftProofEngine()
    snaps = [
        LayerSnapshot("settlement", "ZAR", {"a": 300, "b": 700}),
        LayerSnapshot("ledger", "ZAR", {"a": 400, "b": 600}),
    ]
    assert eng.prove_conservation(snaps, expected_total=1000) is True
    assert eng.prove_conservation(snaps, expected_total=999) is False


def test_conservation_proof_empty_fails_closed():
    eng = DriftProofEngine()
    with pytest.raises(DriftProofError):
        eng.prove_conservation([], expected_total=0)


def test_corrective_plan_is_forward_only_toward_authoritative():
    eng = DriftProofEngine()
    settlement = LayerSnapshot("settlement", "ZAR", {"acctA": 100})
    ledger = LayerSnapshot("ledger", "ZAR", {"acctA": 90})
    report = eng.diff_layers(settlement, ledger)
    plan = eng.corrective_plan(report, authoritative_layer="settlement")
    assert len(plan) == 1
    entry = plan[0]
    # ledger lags by 10; correction credits ledger +10
    assert entry.target_layer == "ledger" and entry.amount_minor == 10


def test_corrective_plan_rejects_unknown_authoritative_layer():
    eng = DriftProofEngine()
    report = eng.diff_layers(
        LayerSnapshot("settlement", "ZAR", {"a": 1}),
        LayerSnapshot("ledger", "ZAR", {"a": 2}),
    )
    with pytest.raises(DriftProofError):
        eng.corrective_plan(report, authoritative_layer="vault")
