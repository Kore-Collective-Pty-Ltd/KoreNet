"""Deterministic engine + security tests for Corridor Performance Intelligence."""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest
from corridor.config import Settings
from corridor.corridor import (
    percentile,
    score_corridor,
    score_corridors,
    success_rate,
)
from corridor.models import CorridorSnapshot, CorridorStatus
from corridor.runbooks import (
    RB_RAISE_SLA_ALERT,
    RB_RENEGOTIATE_FEE,
    RB_REROUTE_CORRIDOR,
    RB_THROTTLE_CORRIDOR,
)
from corridor.security import JwtVerifier, LickSigner, SecurityError
from corridor.upstream import UpstreamClient, UpstreamError


def test_corridor_statuses(settings, c_healthy, c_lat, c_succ, c_cost, c_throttle):
    assert score_corridor(c_healthy, settings).status == CorridorStatus.HEALTHY
    assert score_corridor(c_lat, settings).status == CorridorStatus.FAILING
    assert score_corridor(c_succ, settings).status == CorridorStatus.FAILING
    assert score_corridor(c_cost, settings).status == CorridorStatus.DEGRADED
    assert score_corridor(c_throttle, settings).status == CorridorStatus.DEGRADED


def test_success_rate_exact():
    assert success_rate(90, 100) == Decimal("0.9000")
    assert success_rate(1, 3) == Decimal("0.3333")
    assert success_rate(5, 0) == Decimal("0")
    assert success_rate(1000, 1000) == Decimal("1.0000")


def test_percentile():
    samples = [10, 20, 30, 40, 50]
    assert percentile(samples, 50) == 30
    assert percentile(samples, 95) == 50
    assert percentile(samples, 99) == 50
    assert percentile([], 95) == 0
    assert percentile([42], 50) == 42


def test_latency_breach_and_headroom(settings, c_lat, c_healthy):
    breached = score_corridor(c_lat, settings)
    assert breached.latency_breach is True
    assert breached.latency_headroom_ms == settings.max_p95_latency_ms - 8000
    ok = score_corridor(c_healthy, settings)
    assert ok.latency_breach is False
    assert ok.latency_headroom_ms == settings.max_p95_latency_ms - 1000


def test_cost_and_spread_flags(settings, c_cost):
    scored = score_corridor(c_cost, settings)
    assert scored.cost_breach is True
    assert scored.spread_breach is False


def test_tail_variance_degraded(settings, c_throttle):
    scored = score_corridor(c_throttle, settings)
    assert scored.tail_ratio == Decimal("8.00")
    assert scored.status == CorridorStatus.DEGRADED


def test_score_bounds(settings, c_healthy, c_lat, c_succ, c_cost, c_throttle):
    for c in (c_healthy, c_lat, c_succ, c_cost, c_throttle):
        scored = score_corridor(c, settings)
        assert Decimal("0") <= scored.score <= Decimal("1")
    healthy = score_corridor(c_healthy, settings)
    assert healthy.score == Decimal("1.00")


def test_engine_signed_report_counts(engine, snapshot):
    report = engine.analyze(snapshot, "corr-1")
    assert report.corridor_count == 5
    assert report.all_healthy is False
    assert report.failing_count == 2
    assert report.degraded_count == 2
    assert report.breach_count == 2
    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"


def test_engine_proposals_all_ids(engine, snapshot):
    report = engine.analyze(snapshot, "corr-2")
    ids = {p.runbook_id for p in report.proposals}
    assert RB_REROUTE_CORRIDOR in ids
    assert RB_RAISE_SLA_ALERT in ids
    assert RB_RENEGOTIATE_FEE in ids
    assert RB_THROTTLE_CORRIDOR in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"


def test_latency_projection(engine, snapshot):
    views = engine.latency(snapshot)
    assert len(views) == 5
    breached = [v for v in views if v.breach]
    assert any(v.corridor_id == "cor-latency" for v in breached)


def test_routing_recommendations(engine, snapshot):
    recs = engine.routing(snapshot)
    by_route = {r.route_key: r for r in recs}
    assert len(recs) == 4
    za_us = by_route["ZA->US:ZAR/USD"]
    assert za_us.preferred_corridor_id == "cor-healthy"
    assert za_us.reroute_advised is True
    ng_gb = by_route["NG->GB:NGN/GBP"]
    assert ng_gb.reroute_advised is True


def test_ordering_failing_first(settings, snapshot):
    scored = score_corridors(snapshot.corridors, settings)
    assert scored[0].status == CorridorStatus.FAILING
    assert scored[-1].status == CorridorStatus.HEALTHY


def test_lick_sign_and_verify(signer):
    payload = {"a": 1, "b": "two"}
    sig = signer.sign(payload)
    assert sig.algorithm == "HMAC-SHA256"
    assert signer.verify(payload, sig.to_dict()) is True
    assert signer.verify({"a": 2}, sig.to_dict()) is False


def test_lick_disabled_refuses():
    settings = Settings(lick_key=None, lick_allow_dev_key=False)
    signer = LickSigner(settings)
    assert signer.enabled is False
    with pytest.raises(SecurityError) as exc:
        signer.sign({"x": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"
    assert exc.value.http_status == 503


def test_jwt_enforced_missing_token():
    settings = Settings(auth_enforce=True, jwt_public_key="dummy")
    verifier = JwtVerifier(settings)
    with pytest.raises(SecurityError) as exc:
        verifier.verify(None)
    assert exc.value.code == "JWT_MISSING"
    assert exc.value.http_status == 401


def test_jwt_not_enforced_anonymous():
    settings = Settings(auth_enforce=False)
    verifier = JwtVerifier(settings)
    claims = verifier.verify(None)
    assert claims["sub"] == "anonymous"
    assert claims["enforced"] is False


def test_upstream_not_configured_fail_closed():
    settings = Settings(metrics_api_base_url=None)
    client = UpstreamClient(settings)
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.snapshot())
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"
    assert exc.value.http_status == 503


def test_parse_snapshot_roundtrip():
    payload = {
        "corridors": [
            {
                "corridorId": "x1",
                "source": "ZA",
                "destination": "US",
                "currencyPair": "ZAR/USD",
                "rail": "SWIFT",
                "total": 10,
                "successes": 10,
                "failures": 0,
                "p95Ms": 900,
                "avgCostRatio": "0.004",
                "fxSpreadBps": "8",
            }
        ]
    }
    snap = UpstreamClient.parse_snapshot(payload)
    assert isinstance(snap, CorridorSnapshot)
    assert len(snap.corridors) == 1
    assert snap.corridors[0].corridor_id == "x1"
    assert snap.corridors[0].avg_cost_ratio == Decimal("0.004")
