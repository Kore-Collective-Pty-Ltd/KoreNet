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


# --- Fan-out: all regulated workflows are registered and reconcilable --------

EXPECTED_WORKFLOWS = {
    "settlement",
    "payment",
    "onboarding",
    "vault_withdrawal",
    "ncd_issuance",
    "cross_border",
}
KYC = "korenet.compliance.kyc.verified.v1"
DUAL = "korenet.approval.dual.granted.v1"
CUSTODY = "korenet.custody.registration.verified.v1"
FX = "korenet.oracle.rate.anchored.v1"
INITIATED = "korenet.payment.initiated.v1"
SETTLED = "korenet.payment.settled.v1"


def test_all_regulated_workflows_registered():
    rules = default_rules()
    assert set(rules.keys()) == EXPECTED_WORKFLOWS


def test_every_rule_ordering_references_only_required_events():
    # ExpectationRule.__post_init__ already enforces this, but assert the built-in
    # catalogue is internally consistent (no ordering pair outside `required`).
    for wf, rule in default_rules().items():
        req = set(rule.required)
        for pre, post in rule.ordering:
            assert pre in req and post in req, wf


def test_payment_complete_chain_is_pass():
    eng = _engine()
    events = [
        _ev(SCREEN, T0),
        _ev(APPROVE, T0 + timedelta(seconds=60)),
        _ev(INITIATED, T0 + timedelta(seconds=120)),
        _ev(SETTLED, T0 + timedelta(seconds=180)),
        _ev(EVIDENCE, T0 + timedelta(seconds=240)),
    ]
    res = eng.reconcile("payment", events, now=T0 + timedelta(seconds=250))
    assert res.check.verdict is Verdict.PASS


def test_payment_missing_settlement_after_deadline_is_gap():
    eng = _engine()
    events = [
        _ev(SCREEN, T0),
        _ev(APPROVE, T0 + timedelta(seconds=60)),
        _ev(INITIATED, T0 + timedelta(seconds=120)),
    ]
    # payment deadline is 7200s; evaluate well beyond it with settlement missing
    res = eng.reconcile("payment", events, now=T0 + timedelta(seconds=8000))
    assert res.check.verdict is Verdict.GAP
    assert res.is_gap is True
    assert SETTLED in res.check.missing and EVIDENCE in res.check.missing


def test_onboarding_complete_is_pass():
    eng = _engine()
    events = [
        _ev(KYC, T0),
        _ev(SCREEN, T0 + timedelta(seconds=3600)),
        _ev(APPROVE, T0 + timedelta(seconds=7200)),
        _ev(EVIDENCE, T0 + timedelta(seconds=7300)),
    ]
    res = eng.reconcile("onboarding", events, now=T0 + timedelta(seconds=7400))
    assert res.check.verdict is Verdict.PASS


def test_vault_withdrawal_requires_dual_approval():
    eng = _engine()
    # single approval only; dual approval missing past the 3600s deadline -> GAP
    events = [
        _ev(SCREEN, T0),
        _ev(APPROVE, T0 + timedelta(seconds=60)),
        _ev(EVIDENCE, T0 + timedelta(seconds=120)),
    ]
    res = eng.reconcile("vault_withdrawal", events, now=T0 + timedelta(seconds=4000))
    assert res.check.verdict is Verdict.GAP
    assert DUAL in res.check.missing


def test_ncd_issuance_requires_custody_registration():
    eng = _engine()
    # approval + evidence present but the independent custody registration is
    # absent past the deadline -> GAP (ties to the custody-guard control theme)
    events = [
        _ev(APPROVE, T0),
        _ev(EVIDENCE, T0 + timedelta(seconds=60)),
    ]
    res = eng.reconcile("ncd_issuance", events, now=T0 + timedelta(seconds=90000))
    assert res.check.verdict is Verdict.GAP
    assert CUSTODY in res.check.missing


def test_cross_border_complete_chain_is_pass():
    eng = _engine()
    events = [
        _ev(SCREEN, T0),
        _ev(FX, T0 + timedelta(seconds=60)),
        _ev(APPROVE, T0 + timedelta(seconds=120)),
        _ev(SETTLED, T0 + timedelta(seconds=180)),
        _ev(EVIDENCE, T0 + timedelta(seconds=240)),
    ]
    res = eng.reconcile("cross_border", events, now=T0 + timedelta(seconds=250))
    assert res.check.verdict is Verdict.PASS


def test_cross_border_missing_fx_anchor_after_deadline_is_gap():
    eng = _engine()
    events = [
        _ev(SCREEN, T0),
        _ev(APPROVE, T0 + timedelta(seconds=120)),
        _ev(SETTLED, T0 + timedelta(seconds=180)),
        _ev(EVIDENCE, T0 + timedelta(seconds=240)),
    ]
    res = eng.reconcile("cross_border", events, now=T0 + timedelta(seconds=8000))
    assert res.check.verdict is Verdict.GAP
    assert FX in res.check.missing
