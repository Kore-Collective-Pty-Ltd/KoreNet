"""Tests for economic intelligence: risk engine (E056) & ecosystem health (E059).

Covers services/shared/economic_intelligence.py.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import economic_intelligence as ei  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


# ---- risk engine + circuit breaker (E056) --------------------------------


def _engine(**kw):
    thresholds = [
        ei.RiskThreshold("exposure", Decimal("1000"), Decimal("5000")),
        ei.RiskThreshold("error_rate", Decimal("5"), Decimal("20")),
    ]
    return ei.RiskEngine(thresholds, clock=lambda: FIXED, **kw)


def test_risk_levels():
    eng = _engine()
    assert eng.observe("error_rate", 1).level == "OK"
    assert eng.observe("error_rate", 10).level == "WARN"
    assert eng.observe("error_rate", 25).level == "CRITICAL"


def test_critical_trips_breaker_and_guard_blocks():
    eng = _engine()
    eng.observe("error_rate", 50)
    assert eng.breaker.tripped is True
    with pytest.raises(ei.RiskError, match="circuit breaker tripped"):
        eng.guard()


def test_guard_passes_when_not_tripped():
    eng = _engine()
    eng.observe("error_rate", 1)
    eng.guard()  # no raise


def test_breaker_reset():
    eng = _engine()
    eng.observe("error_rate", 50)
    eng.breaker.reset()
    eng.guard()  # no raise after reset


def test_unknown_signal_rejected():
    eng = _engine()
    with pytest.raises(ei.RiskError, match="unknown risk signal"):
        eng.observe("nope", 1)


def test_threshold_ordering_validated():
    with pytest.raises(ei.RiskError, match="warn_at"):
        ei.RiskThreshold("x", Decimal("10"), Decimal("5"))


def test_breach_event_emitted():
    events = []
    eng = _engine(event_sink=lambda s, b: events.append(s))
    eng.observe("error_rate", 50)
    assert "risk.breach" in events


# ---- ecosystem health (E059) ---------------------------------------------


def test_health_weighted_overall():
    health = ei.EcosystemHealth(
        {"liquidity": 2, "participation": 1, "reconciliation": 1, "agents": 1}
    )
    out = health.score(
        {"liquidity": 90, "participation": 80, "reconciliation": 100, "agents": 70}
    )
    # weighted: (90*2 + 80 + 100 + 70) / 5 = 86.0
    assert Decimal(out["overall"]) == Decimal("86.00")
    assert out["status"] == "HEALTHY"


def test_health_status_bands():
    health = ei.EcosystemHealth({"x": 1})
    assert health.score({"x": 90})["status"] == "HEALTHY"
    assert health.score({"x": 60})["status"] == "DEGRADED"
    assert health.score({"x": 10})["status"] == "CRITICAL"


def test_health_clamps_subscores():
    health = ei.EcosystemHealth({"x": 1})
    out = health.score({"x": 150})
    assert Decimal(out["overall"]) == Decimal("100.00")


def test_health_missing_subscore_fails_closed():
    health = ei.EcosystemHealth({"a": 1, "b": 1})
    with pytest.raises(ei.HealthError, match="missing"):
        health.score({"a": 50})


def test_health_weight_validation():
    with pytest.raises(ei.HealthError):
        ei.EcosystemHealth({})
    with pytest.raises(ei.HealthError):
        ei.EcosystemHealth({"a": -1})
    with pytest.raises(ei.HealthError):
        ei.EcosystemHealth({"a": 0})
