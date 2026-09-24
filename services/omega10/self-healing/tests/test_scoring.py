"""Tests for health scoring and anomaly detection."""

from __future__ import annotations

from shi.anomaly import AnomalyDetector
from shi.config import get_settings
from shi.health_scoring import HealthScorer
from shi.models import AnomalyDirection, HealthState


def _by_name(snapshot):
    return {s.name: s for s in snapshot.services}


def test_healthy_service_scores_high(snapshot):
    scorer = HealthScorer(get_settings())
    h = scorer.score(_by_name(snapshot)["reporting"])
    assert h.state == HealthState.HEALTHY
    assert h.score >= 0.8
    assert not h.requires_attention
    assert not h.crash_looping


def test_crashloop_service_is_critical(snapshot):
    scorer = HealthScorer(get_settings())
    h = scorer.score(_by_name(snapshot)["ledger-db"])
    assert h.crash_looping
    assert h.state in (HealthState.CRITICAL, HealthState.UNHEALTHY)
    assert h.requires_attention
    assert h.reasons  # explainable penalties


def test_failed_rollout_penalized(snapshot):
    scorer = HealthScorer(get_settings())
    h = scorer.score(_by_name(snapshot)["settlement-worker"])
    assert any(r.factor == "rollout_failed" for r in h.reasons)
    assert h.requires_attention


def test_saturated_service_degraded(snapshot):
    scorer = HealthScorer(get_settings())
    h = scorer.score(_by_name(snapshot)["gateway"])
    assert any("saturation" in r.factor for r in h.reasons)
    assert any(r.factor == "latency_slo" for r in h.reasons)


def test_anomaly_detects_latency_spike(snapshot):
    detector = AnomalyDetector(get_settings())
    anomalies = detector.detect_all(snapshot.metrics)
    assert anomalies
    top = anomalies[0]
    assert top.metric == "latency_p95_ms"
    assert top.direction == AnomalyDirection.SPIKE
    assert top.value == 900
