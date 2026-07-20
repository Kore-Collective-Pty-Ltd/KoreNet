"""Unit tests for the Phase 4 features: silence, predictive gaps, auto-hold, dashboard.

All pure / deterministic — no Azure, no network, fixed timestamps.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from eventcompliance.autohold import (
    HOLD_RUNBOOK,
    HoldRecommender,
    build_hold_envelope,
)
from eventcompliance.dashboard import build_summary, render_html
from eventcompliance.engine import ComplianceEngine
from eventcompliance.models import ControlCheck, ObservedEvent, Verdict
from eventcompliance.predictive import (
    GapForecaster,
    RiskLevel,
    build_forecast_envelope,
)
from eventcompliance.rules import (
    APPROVAL,
    EVIDENCE_ANCHORED,
    SCREENING,
    default_rules,
)
from eventcompliance.silence import SilenceDetector, build_silence_envelope

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def _ev(event_type: str, corr: str, at: datetime) -> ObservedEvent:
    return ObservedEvent(event_type=event_type, correlation_id=corr, occurred_at=at)


# --------------------------------------------------------------------------- #
# Silence detection
# --------------------------------------------------------------------------- #
def test_silence_transition_and_recovery():
    det = SilenceDetector(thresholds={"settlement": 300}, default_seconds=900)
    det.record("settlement", T0)

    # inside window — no alert
    assert det.evaluate(T0 + timedelta(seconds=100)) == []

    # past threshold — one SILENT transition (only once)
    alerts = det.evaluate(T0 + timedelta(seconds=400))
    assert len(alerts) == 1 and alerts[0].state == "SILENT"
    assert alerts[0].stream == "settlement"
    assert det.evaluate(T0 + timedelta(seconds=500)) == []  # de-duplicated

    # activity resumes then re-evaluated inside window — RECOVERED transition
    det.record("settlement", T0 + timedelta(seconds=600))
    alerts = det.evaluate(T0 + timedelta(seconds=650))
    assert len(alerts) == 1 and alerts[0].state == "RECOVERED"


def test_silence_never_seen_does_not_alert():
    det = SilenceDetector(thresholds={"payment": 60})
    # threshold configured but no activity recorded -> cannot deterministically alert
    assert det.evaluate(T0 + timedelta(hours=1)) == []


def test_silence_envelope_and_snapshot():
    det = SilenceDetector(default_seconds=100)
    det.record("payment", T0)
    alert = det.evaluate(T0 + timedelta(seconds=200))[0]
    env = build_silence_envelope(alert)
    assert env["eventType"].endswith("stream.silence.v1")
    assert env["severity"] == "HIGH"
    snap = det.snapshot(T0 + timedelta(seconds=200))
    assert snap["streams"]["payment"]["silent"] is True


# --------------------------------------------------------------------------- #
# Predictive gap detection
# --------------------------------------------------------------------------- #
def test_forecast_ok_when_complete():
    rule = default_rules()["settlement"]
    fc = GapForecaster()
    events = [
        _ev(SCREENING, "c1", T0),
        _ev(APPROVAL, "c1", T0 + timedelta(seconds=1)),
        _ev(EVIDENCE_ANCHORED, "c1", T0 + timedelta(seconds=2)),
    ]
    out = fc.assess(rule, events, now=T0 + timedelta(seconds=3))
    assert out.risk is RiskLevel.OK


def test_forecast_at_risk_then_likely_gap():
    rule = default_rules()["settlement"]  # deadline 3600s
    fc = GapForecaster(warn_bps=6000, critical_bps=8500)
    events = [_ev(SCREENING, "c2", T0)]  # missing APPROVAL + EVIDENCE

    ok = fc.assess(rule, events, now=T0 + timedelta(seconds=600))  # ~16%
    assert ok.risk is RiskLevel.OK

    at_risk = fc.assess(rule, events, now=T0 + timedelta(seconds=2400))  # ~66%
    assert at_risk.risk is RiskLevel.AT_RISK
    assert at_risk.seconds_to_deadline > 0

    likely = fc.assess(rule, events, now=T0 + timedelta(seconds=3200))  # ~88%
    assert likely.risk is RiskLevel.LIKELY_GAP

    env = build_forecast_envelope(likely)
    assert env["eventType"].endswith("gap.forecast.v1")
    assert env["severity"] == "HIGH"


def test_forecaster_clamps_critical_below_warn():
    fc = GapForecaster(warn_bps=8000, critical_bps=5000)
    assert fc.critical_bps >= fc.warn_bps


# --------------------------------------------------------------------------- #
# Auto-hold (money workflows, shadow-only)
# --------------------------------------------------------------------------- #
def _gap_check(workflow: str) -> ControlCheck:
    return ControlCheck(
        check_id="chk-1",
        workflow_type=workflow,
        correlation_id="corr-money-1",
        expected=(SCREENING, APPROVAL, EVIDENCE_ANCHORED),
        observed=(SCREENING,),
        missing=(APPROVAL, EVIDENCE_ANCHORED),
        verdict=Verdict.GAP,
        detail="missing approval after deadline",
    )


def test_autohold_recommends_on_money_gap():
    rec = HoldRecommender().recommend(_gap_check("payment"))
    assert rec is not None
    assert rec.runbook_id == HOLD_RUNBOOK
    assert rec.confirmation_phrase.startswith("CONFIRM RUNBOOK EXECUTION:")
    d = rec.to_dict()
    assert d["executionMode"] == "recommendation-only/shadow"


def test_autohold_ignores_non_money_gap():
    assert HoldRecommender().recommend(_gap_check("onboarding")) is None


def test_autohold_ignores_non_gap():
    check = _gap_check("payment")
    passed = ControlCheck(
        check_id=check.check_id,
        workflow_type=check.workflow_type,
        correlation_id=check.correlation_id,
        expected=check.expected,
        observed=check.expected,
        missing=(),
        verdict=Verdict.PASS,
        detail="ok",
    )
    assert HoldRecommender().recommend(passed) is None


def test_autohold_from_likely_gap_forecast():
    rule = default_rules()["settlement"]
    fc = GapForecaster().assess(
        rule, [_ev(SCREENING, "c9", T0)], now=T0 + timedelta(seconds=3400)
    )
    assert fc.risk is RiskLevel.LIKELY_GAP
    rec = HoldRecommender().recommend_from_forecast(fc)
    assert rec is not None and rec.trigger == "LIKELY_GAP"
    env = build_hold_envelope(rec)
    assert env["eventType"].endswith("hold.recommended.v1")
    assert env["severity"] == "CRITICAL"


# --------------------------------------------------------------------------- #
# Dashboard aggregation + render
# --------------------------------------------------------------------------- #
def test_dashboard_summary_and_html():
    engine = ComplianceEngine(default_rules())
    # one GAP settlement instance
    gap = engine.reconcile(
        "settlement", [_ev(SCREENING, "d1", T0)], now=T0 + timedelta(hours=2)
    ).check
    # one PASS settlement instance
    passed = engine.reconcile(
        "settlement",
        [
            _ev(SCREENING, "d2", T0),
            _ev(APPROVAL, "d2", T0 + timedelta(seconds=1)),
            _ev(EVIDENCE_ANCHORED, "d2", T0 + timedelta(seconds=2)),
        ],
        now=T0 + timedelta(seconds=3),
    ).check

    det = SilenceDetector(default_seconds=100)
    det.record("payment", T0)
    det.evaluate(T0 + timedelta(seconds=200))  # mark payment silent

    fc = GapForecaster().assess(
        default_rules()["settlement"],
        [_ev(SCREENING, "d3", T0)],
        now=T0 + timedelta(seconds=2400),
    )
    hold = HoldRecommender().recommend(_gap_check("payment")).to_dict()

    summary = build_summary([gap, passed], [fc], [hold], det.snapshot(), now=T0)
    assert summary["totals"]["checks"] == 2
    assert summary["totals"]["openGaps"] == 1
    assert summary["totals"]["holdsRecommended"] == 1
    assert summary["totals"]["silentStreams"] == 1
    assert summary["byVerdict"]["PASS"] == 1
    assert summary["byVerdict"]["GAP"] == 1

    html_out = render_html(summary)
    assert "KoreNet Event Compliance Monitor" in html_out
    assert "read-only / shadow-mode" in html_out
    assert "Hold recommendations" in html_out
