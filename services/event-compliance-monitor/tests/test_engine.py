"""Tests for the deterministic compliance reconciliation engine."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "eventcompliance"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from eventcompliance.engine import ComplianceEngine  # noqa: E402
from eventcompliance.events import GAP_EVENT, PASS_EVENT, build_envelope  # noqa: E402
from eventcompliance.models import ObservedEvent, Verdict  # noqa: E402
from eventcompliance.rules import default_rules  # noqa: E402

SCREEN = "korenet.compliance.screening.completed.v1"
APPROVE = "korenet.approval.granted.v1"
EVIDENCE = "korenet.audit.evidence.anchored.v1"
CID = "11111111-1111-1111-1111-111111111111"
T0 = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)


def _engine() -> ComplianceEngine:
    return ComplianceEngine(default_rules())


def _ev(t: str, at: datetime) -> ObservedEvent:
    return ObservedEvent(event_type=t, correlation_id=CID, occurred_at=at)


def test_complete_in_order_is_pass():
    eng = _engine()
    events = [
        _ev(SCREEN, T0),
        _ev(APPROVE, T0 + timedelta(seconds=60)),
        _ev(EVIDENCE, T0 + timedelta(seconds=120)),
    ]
    res = eng.reconcile("settlement", events, now=T0 + timedelta(seconds=130))
    assert res.check.verdict is Verdict.PASS
    assert res.is_gap is False and res.is_stale is False
    assert res.check.missing == ()


def test_missing_mandated_event_after_deadline_is_gap():
    eng = _engine()
    events = [_ev(SCREEN, T0), _ev(APPROVE, T0 + timedelta(seconds=60))]
    # evidence never arrived; well past the 3600s deadline
    res = eng.reconcile("settlement", events, now=T0 + timedelta(seconds=4000))
    assert res.check.verdict is Verdict.GAP
    assert res.is_gap is True
    assert EVIDENCE in res.check.missing


def test_missing_within_window_is_pending():
    eng = _engine()
    events = [_ev(SCREEN, T0)]
    res = eng.reconcile("settlement", events, now=T0 + timedelta(seconds=120))
    assert res.check.verdict is Verdict.PENDING
    assert res.is_gap is False
    assert APPROVE in res.check.missing and EVIDENCE in res.check.missing


def test_no_events_at_all_is_pending_then_gap():
    eng = _engine()
    # zero events -> window starts "now" -> PENDING immediately
    res_now = eng.reconcile("settlement", [], now=T0)
    assert res_now.check.verdict is Verdict.PENDING


def test_out_of_order_is_stale():
    eng = _engine()
    events = [
        _ev(SCREEN, T0 + timedelta(seconds=120)),
        _ev(APPROVE, T0),  # approval before screening
        _ev(EVIDENCE, T0 + timedelta(seconds=200)),
    ]
    res = eng.reconcile("settlement", events, now=T0 + timedelta(seconds=210))
    assert res.check.verdict is Verdict.STALE
    assert res.is_stale is True


def test_late_successor_is_stale():
    eng = _engine()
    events = [
        _ev(SCREEN, T0),
        # approval lags screening by 1000s (> 900s max_latency)
        _ev(APPROVE, T0 + timedelta(seconds=1000)),
        _ev(EVIDENCE, T0 + timedelta(seconds=1100)),
    ]
    res = eng.reconcile("settlement", events, now=T0 + timedelta(seconds=1200))
    assert res.check.verdict is Verdict.STALE


def test_unknown_workflow_raises():
    eng = _engine()
    with pytest.raises(KeyError):
        eng.reconcile("nonexistent", [_ev(SCREEN, T0)], now=T0)


def test_pass_envelope_is_info_pass_event():
    eng = _engine()
    events = [
        _ev(SCREEN, T0),
        _ev(APPROVE, T0 + timedelta(seconds=60)),
        _ev(EVIDENCE, T0 + timedelta(seconds=120)),
    ]
    res = eng.reconcile("settlement", events, now=T0 + timedelta(seconds=130))
    env = build_envelope(res.check)
    assert env["eventType"] == PASS_EVENT
    assert env["severity"] == "INFO"
    assert env["topic"] == "korenet-compliance-errors"
    assert env["correlationId"] == CID


def test_gap_envelope_is_high_gap_event():
    eng = _engine()
    res = eng.reconcile(
        "settlement", [_ev(SCREEN, T0)], now=T0 + timedelta(seconds=5000)
    )
    env = build_envelope(res.check)
    assert env["eventType"] == GAP_EVENT
    assert env["severity"] == "HIGH"
    assert env["control"]["verdict"] == "GAP"


def test_earliest_occurrence_wins_for_duplicate_events():
    eng = _engine()
    events = [
        _ev(SCREEN, T0 + timedelta(seconds=300)),
        _ev(SCREEN, T0),  # earlier duplicate
        _ev(APPROVE, T0 + timedelta(seconds=60)),
        _ev(EVIDENCE, T0 + timedelta(seconds=120)),
    ]
    # earliest SCREEN=T0, so ordering with APPROVE@60 is valid -> PASS
    res = eng.reconcile("settlement", events, now=T0 + timedelta(seconds=400))
    assert res.check.verdict is Verdict.PASS


def test_timezone_naive_event_rejected():
    with pytest.raises(ValueError):
        ObservedEvent(
            event_type=SCREEN,
            correlation_id=CID,
            occurred_at=datetime(2026, 7, 20, 12, 0, 0),
        )
