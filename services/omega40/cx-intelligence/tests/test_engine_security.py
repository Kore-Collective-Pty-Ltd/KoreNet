"""Deterministic scoring + fail-closed security tests for CX Intelligence."""

from __future__ import annotations

from decimal import Decimal

import pytest
from cx.config import Settings
from cx.cx import dropoff_rate, rate, score_funnels
from cx.engine import CxEngine
from cx.models import Funnel, JourneySnapshot
from cx.runbooks import (
    RB_ESCALATE_FRICTION,
    RB_NUDGE_ACTIVATION,
    RB_SIMPLIFY_STEP,
    RB_TRIGGER_OUTREACH,
)
from cx.security import JwtVerifier, LickSigner, SecurityError
from cx.upstream import UpstreamClient, UpstreamError


# ---------------------------------------------------------------------------
# Exact arithmetic
# ---------------------------------------------------------------------------
def test_rate_is_exact_decimal() -> None:
    assert rate(90, 100) == Decimal("0.9000")
    assert rate(1, 3) == Decimal("0.3333")
    assert rate(1000, 1000) == Decimal("1.0000")
    assert rate(5, 0) == Decimal("0")


def test_dropoff_rate_is_exact_decimal() -> None:
    assert dropoff_rate(1000, 650) == Decimal("0.3500")
    assert dropoff_rate(1000, 1000) == Decimal("0")
    assert dropoff_rate(0, 0) == Decimal("0")
    # completed above entered clamps missed to zero.
    assert dropoff_rate(100, 120) == Decimal("0")


# ---------------------------------------------------------------------------
# Status classification
# ---------------------------------------------------------------------------
def test_healthy_funnel_scores_max(settings: Settings, f_healthy: Funnel) -> None:
    scored = score_funnels([f_healthy], settings)
    fs = scored[0]
    assert fs.status.value == "HEALTHY"
    assert fs.score == Decimal("1.00")
    assert fs.activation_breach is False
    assert fs.dropoff_breach is False
    assert fs.friction_breach is False
    assert fs.ttv_breach is False
    assert fs.conversion_weak is False


def test_activation_miss_is_failing(settings: Settings, f_activation: Funnel) -> None:
    fs = score_funnels([f_activation], settings)[0]
    assert fs.status.value == "FAILING"
    assert fs.activation_breach is True
    assert fs.dropoff_breach is False
    assert fs.activation_rate == Decimal("0.5500")


def test_dropoff_breach_is_failing(settings: Settings, f_dropoff: Funnel) -> None:
    fs = score_funnels([f_dropoff], settings)[0]
    assert fs.status.value == "FAILING"
    assert fs.dropoff_breach is True
    assert fs.activation_breach is False
    assert fs.worst_dropoff_stage_id == "signup"
    assert fs.worst_dropoff_rate == Decimal("0.3500")


def test_friction_breach_is_degraded(settings: Settings, f_friction: Funnel) -> None:
    fs = score_funnels([f_friction], settings)[0]
    assert fs.status.value == "DEGRADED"
    assert fs.friction_breach is True
    assert fs.activation_breach is False
    assert fs.dropoff_breach is False
    assert fs.friction_density == Decimal("0.2500")
    assert fs.total_friction_events == 250


def test_weak_conversion_is_degraded(settings: Settings, f_outreach: Funnel) -> None:
    fs = score_funnels([f_outreach], settings)[0]
    assert fs.status.value == "DEGRADED"
    assert fs.conversion_weak is True
    assert fs.activation_breach is False
    assert fs.dropoff_breach is False
    assert fs.conversion_rate == Decimal("0.3430")


def test_ttv_breach_is_degraded(settings: Settings, f_ttv: Funnel) -> None:
    fs = score_funnels([f_ttv], settings)[0]
    assert fs.status.value == "DEGRADED"
    assert fs.ttv_breach is True
    assert fs.activation_breach is False
    assert fs.time_to_value_hours == Decimal("60")


def test_scores_are_bounded(settings: Settings, snapshot: JourneySnapshot) -> None:
    for fs in score_funnels(snapshot.funnels, settings):
        assert Decimal("0.00") <= fs.score <= Decimal("1.00")


def test_worst_status_sorts_first(
    settings: Settings, snapshot: JourneySnapshot
) -> None:
    scored = score_funnels(snapshot.funnels, settings)
    assert scored[0].status.value == "FAILING"
    assert scored[-1].status.value == "HEALTHY"


# ---------------------------------------------------------------------------
# Engine report + PROPOSE-ONLY runbooks
# ---------------------------------------------------------------------------
def test_analyze_report_counts(engine: CxEngine, snapshot: JourneySnapshot) -> None:
    report = engine.analyze(snapshot, "corr-cx-1")
    assert report.correlation_id == "corr-cx-1"
    assert report.funnel_count == 5
    assert report.failing_count == 2
    assert report.degraded_count == 2
    assert report.breach_count == 3
    assert report.all_healthy is False
    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"


def test_analyze_emits_all_runbook_classes(
    engine: CxEngine, snapshot: JourneySnapshot
) -> None:
    report = engine.analyze(snapshot, "corr-cx-2")
    ids = {p.runbook_id for p in report.proposals}
    assert RB_NUDGE_ACTIVATION in ids
    assert RB_SIMPLIFY_STEP in ids
    assert RB_ESCALATE_FRICTION in ids
    assert RB_TRIGGER_OUTREACH in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"
        assert p.correlation_id == "corr-cx-2"


def test_healthy_only_emits_no_proposals(engine: CxEngine, f_healthy: Funnel) -> None:
    report = engine.analyze(JourneySnapshot(funnels=[f_healthy]), "corr-cx-3")
    assert report.all_healthy is True
    assert report.proposals == []


def test_dropoff_view(engine: CxEngine, snapshot: JourneySnapshot) -> None:
    views = engine.dropoff(snapshot)
    assert len(views) == 5
    dv = next(v for v in views if v.funnel_id == "fun-dropoff")
    assert dv.dropoff_breach is True
    assert dv.worst_dropoff_stage_id == "signup"
    assert dv.worst_dropoff_rate == Decimal("0.3500")


def test_friction_view(engine: CxEngine, snapshot: JourneySnapshot) -> None:
    views = engine.friction(snapshot)
    fv = next(v for v in views if v.funnel_id == "fun-friction")
    assert fv.friction_breach is True
    assert fv.total_friction_events == 250
    assert fv.top_friction_stage_id == "signup"
    assert fv.top_friction_stage_events == 150


# ---------------------------------------------------------------------------
# LICK signing — fail-closed
# ---------------------------------------------------------------------------
def test_lick_sign_verify_roundtrip(signer: LickSigner) -> None:
    assert signer.enabled is True
    payload = {"a": 1, "b": "two"}
    sig = signer.sign(payload).to_dict()
    assert sig["algorithm"] == "HMAC-SHA256"
    assert signer.verify(payload, sig) is True
    assert signer.verify({"a": 2, "b": "two"}, sig) is False


def test_lick_disabled_refuses_to_sign() -> None:
    signer = LickSigner(Settings(lick_key=None, lick_allow_dev_key=False))
    assert signer.enabled is False
    with pytest.raises(SecurityError) as exc:
        signer.sign({"x": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"
    assert exc.value.http_status == 503


# ---------------------------------------------------------------------------
# Inbound JWT — fail-closed
# ---------------------------------------------------------------------------
def test_jwt_enforced_missing_token_rejected() -> None:
    verifier = JwtVerifier(Settings(auth_enforce=True, jwt_public_key="dummy"))
    assert verifier.enforced is True
    with pytest.raises(SecurityError) as exc:
        verifier.verify(None)
    assert exc.value.code == "JWT_MISSING"
    assert exc.value.http_status == 401


def test_jwt_not_enforced_is_anonymous() -> None:
    verifier = JwtVerifier(Settings(auth_enforce=False))
    claims = verifier.verify(None)
    assert claims["sub"] == "anonymous"
    assert claims["enforced"] is False


# ---------------------------------------------------------------------------
# Upstream — fail-closed
# ---------------------------------------------------------------------------
@pytest.mark.asyncio
async def test_upstream_not_configured_fails_closed() -> None:
    client = UpstreamClient(Settings(metrics_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        await client.snapshot()
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"
    assert exc.value.http_status == 503


def test_parse_snapshot_roundtrip() -> None:
    payload = {
        "funnels": [
            {
                "funnelId": "fun-x",
                "segment": "retail",
                "channel": "web",
                "activationStageId": "activate",
                "stages": [
                    {
                        "stageId": "signup",
                        "name": "Sign up",
                        "order": 1,
                        "entered": 100,
                        "completed": 90,
                        "medianTimeInStageHours": "2",
                        "frictionEvents": 3,
                    }
                ],
            }
        ],
        "capturedAt": "2026-05-09T00:00:00Z",
    }
    snap = UpstreamClient.parse_snapshot(payload)
    assert len(snap.funnels) == 1
    assert snap.funnels[0].funnel_id == "fun-x"
    assert snap.funnels[0].stages[0].friction_events == 3
