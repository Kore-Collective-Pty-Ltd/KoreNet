"""Tests for the Root Cause Analysis engine (capability #23) — propose-only."""

from __future__ import annotations

import pytest
from rootcause import RootCauseAnalyzer, RootCauseError


def _sig(sid, ts, severity, source="svc", category="infrastructure", corr=None, msg=""):
    return {
        "id": sid,
        "timestamp": ts,
        "severity": severity,
        "source": source,
        "category": category,
        "correlationId": corr,
        "message": msg,
    }


def test_empty_signals_returns_empty_report():
    rca = RootCauseAnalyzer()
    r = rca.analyze([])
    assert r["signalCount"] == 0
    assert r["incidentCount"] == 0
    assert r["incidents"] == []
    assert r["executed"] is False
    assert r["reportId"].startswith("rca-")


def test_non_list_signals_fail_closed():
    rca = RootCauseAnalyzer()
    with pytest.raises(RootCauseError):
        rca.analyze({"not": "a list"})


def test_invalid_severity_fail_closed():
    rca = RootCauseAnalyzer()
    with pytest.raises(RootCauseError):
        rca.analyze([_sig("s1", 1000.0, "BOGUS")])


def test_missing_timestamp_fail_closed():
    rca = RootCauseAnalyzer()
    with pytest.raises(RootCauseError):
        rca.analyze([{"id": "s1", "severity": "HIGH"}])


def test_iso8601_timestamp_parsed():
    rca = RootCauseAnalyzer()
    r = rca.analyze([_sig("s1", "2026-07-20T10:00:00Z", "HIGH")])
    assert r["incidentCount"] == 1
    assert r["incidents"][0]["rootCause"]["id"] == "s1"


def test_correlation_id_clusters_into_one_incident():
    rca = RootCauseAnalyzer()
    signals = [
        _sig(
            "a",
            1000.0,
            "CRITICAL",
            source="settlement",
            category="settlement",
            corr="cid-1",
        ),
        _sig(
            "b", 1005.0, "HIGH", source="api", category="infrastructure", corr="cid-1"
        ),
        _sig(
            "c", 1010.0, "MEDIUM", source="ui", category="infrastructure", corr="cid-1"
        ),
    ]
    r = rca.analyze(signals)
    assert r["incidentCount"] == 1
    inc = r["incidents"][0]
    assert inc["signalCount"] == 3
    # root cause = earliest at peak severity (the CRITICAL settlement signal)
    assert inc["rootCause"]["id"] == "a"
    assert inc["rootCause"]["category"] == "settlement"
    assert inc["severityPeak"] == "CRITICAL"


def test_root_cause_is_earliest_peak_severity_not_latest():
    rca = RootCauseAnalyzer()
    # a downstream CRITICAL fires AFTER the upstream CRITICAL -> earliest wins
    signals = [
        _sig("late", 2000.0, "CRITICAL", corr="c"),
        _sig("early", 1000.0, "CRITICAL", corr="c"),
        _sig("mid", 1500.0, "HIGH", corr="c"),
    ]
    inc = rca.analyze(signals)["incidents"][0]
    assert inc["rootCause"]["id"] == "early"
    # causal chain is temporal order
    assert [c["id"] for c in inc["causalChain"]] == ["early", "mid", "late"]


def test_uncorrelated_signals_window_clustering():
    rca = RootCauseAnalyzer(window_seconds=100.0)
    signals = [
        _sig("x1", 1000.0, "HIGH", source="svcA", category="network"),
        _sig("x2", 1050.0, "MEDIUM", source="svcA", category="network"),
        # far outside window -> separate incident
        _sig("y1", 5000.0, "HIGH", source="svcA", category="network"),
    ]
    r = rca.analyze(signals)
    assert r["incidentCount"] == 2


def test_remediation_is_propose_only_with_phrase():
    rca = RootCauseAnalyzer()
    inc = rca.analyze([_sig("a", 1000.0, "CRITICAL", category="settlement", corr="c")])[
        "incidents"
    ][0]
    rem = inc["proposedRemediation"]
    assert rem["runbookId"] == "RB-SETTLEMENT-RETRY-001"
    assert (
        rem["confirmationPhrase"]
        == "CONFIRM RUNBOOK EXECUTION: RB-SETTLEMENT-RETRY-001"
    )
    assert rem["executed"] is False


def test_unknown_category_maps_to_default_runbook():
    rca = RootCauseAnalyzer()
    inc = rca.analyze(
        [_sig("a", 1000.0, "HIGH", category="martian-anomaly", corr="c")]
    )["incidents"][0]
    assert inc["proposedRemediation"]["runbookId"] == "RB-INFRA-DIAGNOSE-001"


def test_confidence_bounded_and_deterministic():
    rca = RootCauseAnalyzer(window_seconds=100.0)
    signals = [
        _sig("a", 1000.0, "CRITICAL", source="svc", category="vault", corr="c"),
        _sig("b", 1010.0, "HIGH", source="svc", category="vault", corr="c"),
    ]
    r1 = rca.analyze(signals)
    r2 = rca.analyze(signals)
    c1 = r1["incidents"][0]["confidence"]
    c2 = r2["incidents"][0]["confidence"]
    assert c1 == c2  # deterministic
    assert 0.0 < c1 <= 0.99  # never claims absolute certainty


def test_incidents_sorted_most_severe_first():
    rca = RootCauseAnalyzer()
    signals = [
        _sig("low1", 1000.0, "MEDIUM", corr="cid-low"),
        _sig("crit1", 2000.0, "CRITICAL", corr="cid-crit"),
    ]
    r = rca.analyze(signals)
    assert r["incidentCount"] == 2
    assert r["incidents"][0]["severityPeak"] == "CRITICAL"


def test_report_retrievable_by_id():
    rca = RootCauseAnalyzer()
    r = rca.analyze([_sig("a", 1000.0, "HIGH", corr="c")])
    fetched = rca.get(r["reportId"])
    assert fetched is not None
    assert fetched["reportId"] == r["reportId"]
    assert rca.get("rca-does-not-exist") is None


def test_remediation_catalogue_propose_only():
    cat = RootCauseAnalyzer.remediation_catalogue()
    assert cat["proposeOnly"] is True
    assert cat["executed"] is False
    assert "settlement" in cat["categories"]
    for entry in cat["categories"].values():
        assert entry["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION: ")


def test_zero_window_rejected():
    with pytest.raises(RootCauseError):
        RootCauseAnalyzer(window_seconds=0)
