"""Shared pytest fixtures for Customer Journey / CX Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("CX_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("CX_AUTH_ENFORCE", "false")

from cx.config import Settings  # noqa: E402
from cx.engine import CxEngine  # noqa: E402
from cx.models import Funnel, JourneySnapshot, Stage  # noqa: E402
from cx.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings()


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def engine(settings: Settings, signer: LickSigner) -> CxEngine:
    return CxEngine(settings, signer)


@pytest.fixture()
def f_healthy() -> Funnel:
    """Strong onboarding funnel — within all thresholds -> HEALTHY, score 1.00."""
    return Funnel(
        funnel_id="fun-healthy",
        segment="retail",
        channel="mobile",
        cohort="2026-05",
        activation_stage_id="activate",
        stages=[
            Stage(
                stage_id="signup",
                name="Sign up",
                order=1,
                entered=1000,
                completed=950,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
            Stage(
                stage_id="verify",
                name="Verify",
                order=2,
                entered=950,
                completed=900,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
            Stage(
                stage_id="activate",
                name="Activate",
                order=3,
                entered=900,
                completed=850,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
        ],
    )


@pytest.fixture()
def f_activation() -> Funnel:
    """Activation-rate SLA miss (0.55 < 0.60), drops spread so no single stage
    breaches the drop-off ceiling -> FAILING (activation nudge)."""
    return Funnel(
        funnel_id="fun-activation",
        segment="retail",
        channel="web",
        cohort="2026-05",
        activation_stage_id="activate",
        stages=[
            Stage(
                stage_id="signup",
                name="Sign up",
                order=1,
                entered=1000,
                completed=800,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
            Stage(
                stage_id="verify",
                name="Verify",
                order=2,
                entered=800,
                completed=650,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
            Stage(
                stage_id="activate",
                name="Activate",
                order=3,
                entered=650,
                completed=550,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
        ],
    )


@pytest.fixture()
def f_dropoff() -> Funnel:
    """Worst-stage drop-off SLA breach (0.35 > 0.30) at the first step ->
    FAILING (simplify step). Activation stage retains all entrants."""
    return Funnel(
        funnel_id="fun-dropoff",
        segment="sme",
        channel="web",
        cohort="2026-05",
        activation_stage_id="activate",
        stages=[
            Stage(
                stage_id="signup",
                name="Sign up",
                order=1,
                entered=1000,
                completed=650,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
            Stage(
                stage_id="activate",
                name="Activate",
                order=2,
                entered=650,
                completed=650,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
        ],
    )


@pytest.fixture()
def f_friction() -> Funnel:
    """Friction density over ceiling (0.25 > 0.20), no SLA breach ->
    DEGRADED (escalate friction)."""
    return Funnel(
        funnel_id="fun-friction",
        segment="retail",
        channel="mobile",
        cohort="2026-05",
        activation_stage_id="activate",
        stages=[
            Stage(
                stage_id="signup",
                name="Sign up",
                order=1,
                entered=1000,
                completed=900,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=150,
            ),
            Stage(
                stage_id="activate",
                name="Activate",
                order=2,
                entered=900,
                completed=850,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=100,
            ),
        ],
    )


@pytest.fixture()
def f_outreach() -> Funnel:
    """Weak end-to-end conversion (0.343 < 0.40) with each stage at the warn
    band (0.30, not breaching) -> DEGRADED (proactive outreach)."""
    return Funnel(
        funnel_id="fun-outreach",
        segment="sme",
        channel="mobile",
        cohort="2026-05",
        activation_stage_id="signup",
        stages=[
            Stage(
                stage_id="signup",
                name="Sign up",
                order=1,
                entered=1000,
                completed=1000,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
            Stage(
                stage_id="fund",
                name="Fund",
                order=2,
                entered=1000,
                completed=700,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
            Stage(
                stage_id="transact",
                name="Transact",
                order=3,
                entered=700,
                completed=490,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
            Stage(
                stage_id="repeat",
                name="Repeat",
                order=4,
                entered=490,
                completed=343,
                median_time_in_stage_hours=Decimal("1"),
                friction_events=0,
            ),
        ],
    )


@pytest.fixture()
def f_ttv() -> Funnel:
    """Cumulative time-to-value over target (60h > 48h) -> DEGRADED."""
    return Funnel(
        funnel_id="fun-ttv",
        segment="retail",
        channel="web",
        cohort="2026-05",
        activation_stage_id="activate",
        stages=[
            Stage(
                stage_id="signup",
                name="Sign up",
                order=1,
                entered=1000,
                completed=900,
                median_time_in_stage_hours=Decimal("30"),
                friction_events=0,
            ),
            Stage(
                stage_id="activate",
                name="Activate",
                order=2,
                entered=900,
                completed=850,
                median_time_in_stage_hours=Decimal("30"),
                friction_events=0,
            ),
        ],
    )


@pytest.fixture()
def snapshot(
    f_healthy: Funnel,
    f_activation: Funnel,
    f_dropoff: Funnel,
    f_friction: Funnel,
    f_outreach: Funnel,
) -> JourneySnapshot:
    return JourneySnapshot(
        funnels=[f_healthy, f_activation, f_dropoff, f_friction, f_outreach]
    )
