"""Tests for the Agent Diagnostics engine (capabilities #24/#25/#29)."""

from __future__ import annotations

import pytest

from diagnostics import AgentDiagnostics, DiagnosticsError, _percentile


def _feed(diag: AgentDiagnostics, agent: str, latencies, success=True, **kw):
    for lat in latencies:
        diag.ingest(agent, lat, success, **kw)


# --------------------------------------------------------------- ingest guards
def test_ingest_rejects_empty_agent():
    d = AgentDiagnostics()
    with pytest.raises(DiagnosticsError):
        d.ingest("  ", 10.0, True)


def test_ingest_rejects_non_numeric_latency():
    d = AgentDiagnostics()
    with pytest.raises(DiagnosticsError):
        d.ingest("a", "fast", True)


def test_ingest_rejects_negative_and_nonfinite_latency():
    d = AgentDiagnostics()
    with pytest.raises(DiagnosticsError):
        d.ingest("a", -1.0, True)
    with pytest.raises(DiagnosticsError):
        d.ingest("a", float("inf"), True)


def test_ingest_rejects_non_bool_success():
    d = AgentDiagnostics()
    with pytest.raises(DiagnosticsError):
        d.ingest("a", 10.0, 1)  # int, not bool


def test_ingest_rejects_bad_tokens_and_quality():
    d = AgentDiagnostics()
    with pytest.raises(DiagnosticsError):
        d.ingest("a", 10.0, True, tokens=-5)
    with pytest.raises(DiagnosticsError):
        d.ingest("a", 10.0, True, tokens=True)  # bool is not a valid token count
    with pytest.raises(DiagnosticsError):
        d.ingest("a", 10.0, True, quality_score=1.5)
    with pytest.raises(DiagnosticsError):
        d.ingest("a", 10.0, True, quality_score="great")


def test_ingest_returns_stored_sample():
    d = AgentDiagnostics()
    s = d.ingest("agent-x", 42.0, True, tokens=100, quality_score=0.9,
                 correlation_id="cid-1", timestamp=1000.0)
    assert s["agentId"] == "agent-x"
    assert s["latencyMs"] == 42.0
    assert s["tokens"] == 100
    assert s["qualityScore"] == 0.9
    assert s["correlationId"] == "cid-1"
    assert s["seq"] == 1


# ------------------------------------------------------------------ percentile
def test_percentile_nearest_rank():
    vals = [10.0, 20.0, 30.0, 40.0, 50.0]
    assert _percentile(vals, 50.0) == 30.0
    assert _percentile(vals, 95.0) == 50.0
    assert _percentile(vals, 99.0) == 50.0
    assert _percentile([7.0], 50.0) == 7.0


# ------------------------------------------------------------------- reporting
def test_agent_report_requires_samples():
    d = AgentDiagnostics()
    with pytest.raises(DiagnosticsError):
        d.agent_report("nobody")


def test_agent_report_basic_metrics():
    d = AgentDiagnostics(latency_slo_ms=1000.0)
    _feed(d, "a", [100.0, 200.0, 300.0, 400.0, 500.0], success=True,
          quality_score=0.95)
    r = d.agent_report("a")
    assert r["sampleCount"] == 5
    assert r["successRate"] == 1.0
    assert r["errorRate"] == 0.0
    assert r["latencyMs"]["p50"] == 300.0
    assert r["latencyMs"]["max"] == 500.0
    assert r["latencyMs"]["min"] == 100.0
    assert r["status"] == "HEALTHY"
    assert r["latencySloBreached"] is False


def test_error_rate_drives_unhealthy():
    d = AgentDiagnostics()
    # 8 ok + 2 fail = 20% error rate -> UNHEALTHY
    for _ in range(8):
        d.ingest("a", 50.0, True, quality_score=0.99)
    for _ in range(2):
        d.ingest("a", 50.0, False, quality_score=0.99)
    r = d.agent_report("a")
    assert r["errorRate"] == 0.2
    assert r["status"] == "UNHEALTHY"


def test_latency_breach_drives_degraded():
    d = AgentDiagnostics(latency_slo_ms=100.0)
    _feed(d, "a", [500.0, 600.0, 700.0], success=True, quality_score=0.99)
    r = d.agent_report("a")
    assert r["latencySloBreached"] is True
    assert r["status"] in ("DEGRADED", "UNHEALTHY")


def test_low_quality_drives_unhealthy():
    d = AgentDiagnostics()
    _feed(d, "a", [10.0, 20.0], success=True, quality_score=0.10)
    r = d.agent_report("a")
    assert r["status"] == "UNHEALTHY"


def test_quality_absent_redistributes_weight():
    d = AgentDiagnostics(latency_slo_ms=1000.0)
    _feed(d, "a", [10.0, 20.0, 30.0], success=True)  # no quality scores
    r = d.agent_report("a")
    assert r["avgQualityScore"] is None
    # perfect success + within SLO -> health 1.0, HEALTHY
    assert r["healthScore"] == 1.0
    assert r["status"] == "HEALTHY"


def test_throughput_none_for_zero_span():
    d = AgentDiagnostics()
    d.ingest("a", 10.0, True, timestamp=1000.0)
    d.ingest("a", 20.0, True, timestamp=1000.0)
    r = d.agent_report("a")
    assert r["throughputPerSec"] is None


def test_throughput_computed_over_span():
    d = AgentDiagnostics()
    d.ingest("a", 10.0, True, timestamp=1000.0)
    d.ingest("a", 20.0, True, timestamp=1002.0)
    d.ingest("a", 30.0, True, timestamp=1004.0)
    r = d.agent_report("a")
    assert r["throughputPerSec"] == round(3 / 4.0, 6)


def test_tokens_aggregation():
    d = AgentDiagnostics()
    d.ingest("a", 10.0, True, tokens=100)
    d.ingest("a", 20.0, True, tokens=300)
    r = d.agent_report("a")
    assert r["totalTokens"] == 400
    assert r["avgTokens"] == 200.0


def test_determinism_same_input_same_output():
    d1 = AgentDiagnostics()
    d2 = AgentDiagnostics()
    for d in (d1, d2):
        d.ingest("a", 100.0, True, quality_score=0.9, timestamp=1000.0)
        d.ingest("a", 200.0, False, quality_score=0.8, timestamp=1001.0)
        d.ingest("a", 300.0, True, quality_score=0.7, timestamp=1002.0)
    assert d1.agent_report("a") == d2.agent_report("a")


def test_fleet_report_empty_state():
    d = AgentDiagnostics()
    fr = d.fleet_report()
    assert fr["agentCount"] == 0
    assert fr["totalSamples"] == 0
    assert fr["fleetStatus"] == "HEALTHY"
    assert fr["fleetHealthScore"] == 1.0
    assert fr["agents"] == []


def test_fleet_report_sorted_and_worst_status():
    d = AgentDiagnostics(latency_slo_ms=1000.0)
    _feed(d, "beta", [10.0, 20.0], success=True, quality_score=0.99)
    # alpha has high error rate -> UNHEALTHY
    for _ in range(8):
        d.ingest("alpha", 10.0, True, quality_score=0.99)
    for _ in range(2):
        d.ingest("alpha", 10.0, False, quality_score=0.99)
    fr = d.fleet_report()
    assert fr["agentCount"] == 2
    assert [a["agentId"] for a in fr["agents"]] == ["alpha", "beta"]
    assert fr["fleetStatus"] == "UNHEALTHY"
    assert fr["statusCounts"]["UNHEALTHY"] == 1
    assert d.agents() == ["alpha", "beta"]


def test_max_samples_bounded():
    d = AgentDiagnostics(max_samples=3)
    _feed(d, "a", [1.0, 2.0, 3.0, 4.0, 5.0], success=True)
    r = d.agent_report("a")
    assert r["sampleCount"] == 3
    # only the last 3 retained
    assert r["latencyMs"]["min"] == 3.0
    assert r["latencyMs"]["max"] == 5.0


def test_constructor_validates_params():
    with pytest.raises(DiagnosticsError):
        AgentDiagnostics(max_samples=0)
    with pytest.raises(DiagnosticsError):
        AgentDiagnostics(latency_slo_ms=0)
