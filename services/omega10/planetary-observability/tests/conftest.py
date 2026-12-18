"""Shared pytest fixtures for the Planetary Observability Mesh test suite.

The dev LICK key must be permitted BEFORE any pom module imports so that the
module-level signer/singletons initialise with signing enabled.
"""

from __future__ import annotations

import os

os.environ.setdefault("POM_LICK_ALLOW_DEV_KEY", "true")

from typing import List  # noqa: E402

import pytest  # noqa: E402
from pom.config import Settings  # noqa: E402
from pom.models import (  # noqa: E402
    ObservabilitySnapshot,
    RegionProfile,
    RegionSignal,
    SloTarget,
)
from pom.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def regions() -> List[RegionProfile]:
    return [
        RegionProfile(regionId="af-jhb-1", tier="primary", capacityWeight=3.0),
        RegionProfile(regionId="eu-lon-1", tier="primary", capacityWeight=2.0),
        RegionProfile(regionId="us-nyc-1", tier="secondary", capacityWeight=1.0),
        RegionProfile(regionId="ap-sin-1", tier="secondary", capacityWeight=1.0),
    ]


@pytest.fixture
def slos() -> List[SloTarget]:
    return [
        SloTarget(service="settlement", availabilityTarget=0.999, windowHours=24.0),
        SloTarget(service="ledger", availabilityTarget=0.9995, windowHours=24.0),
    ]


@pytest.fixture
def healthy_signals() -> List[RegionSignal]:
    return [
        RegionSignal(
            regionId="af-jhb-1",
            service="settlement",
            healthScore=0.99,
            latencyP50Ms=40.0,
            latencyP95Ms=90.0,
            latencyP99Ms=120.0,
            errorRate=0.001,
            saturation=0.3,
            requestRate=1000.0,
            ts="2026-07-12T00:00:00Z",
        ),
        RegionSignal(
            regionId="eu-lon-1",
            service="settlement",
            healthScore=0.985,
            latencyP50Ms=42.0,
            latencyP95Ms=95.0,
            latencyP99Ms=130.0,
            errorRate=0.002,
            saturation=0.35,
            requestRate=800.0,
            ts="2026-07-12T00:00:10Z",
        ),
        RegionSignal(
            regionId="us-nyc-1",
            service="settlement",
            healthScore=0.98,
            latencyP50Ms=45.0,
            latencyP95Ms=100.0,
            latencyP99Ms=140.0,
            errorRate=0.002,
            saturation=0.4,
            requestRate=600.0,
            ts="2026-07-12T00:00:20Z",
        ),
        RegionSignal(
            regionId="ap-sin-1",
            service="settlement",
            healthScore=0.975,
            latencyP50Ms=48.0,
            latencyP95Ms=105.0,
            latencyP99Ms=150.0,
            errorRate=0.003,
            saturation=0.45,
            requestRate=500.0,
            ts="2026-07-12T00:00:30Z",
        ),
    ]


@pytest.fixture
def degraded_signals() -> List[RegionSignal]:
    """settlement healthy in 3 regions, critically degraded in ap-sin-1;
    ledger degraded in two correlated regions."""
    return [
        RegionSignal(
            regionId="af-jhb-1",
            service="settlement",
            healthScore=0.99,
            latencyP95Ms=90.0,
            errorRate=0.001,
            saturation=0.3,
            requestRate=1000.0,
            ts="2026-07-12T00:00:00Z",
        ),
        RegionSignal(
            regionId="eu-lon-1",
            service="settlement",
            healthScore=0.985,
            latencyP95Ms=95.0,
            errorRate=0.002,
            saturation=0.35,
            requestRate=800.0,
            ts="2026-07-12T00:00:05Z",
        ),
        RegionSignal(
            regionId="us-nyc-1",
            service="settlement",
            healthScore=0.98,
            latencyP95Ms=100.0,
            errorRate=0.002,
            saturation=0.4,
            requestRate=600.0,
            ts="2026-07-12T00:00:10Z",
        ),
        RegionSignal(
            regionId="ap-sin-1",
            service="settlement",
            healthScore=0.10,
            latencyP95Ms=2200.0,
            errorRate=0.45,
            saturation=0.98,
            requestRate=500.0,
            ts="2026-07-12T00:00:15Z",
        ),
        RegionSignal(
            regionId="af-jhb-1",
            service="ledger",
            healthScore=0.35,
            latencyP95Ms=800.0,
            errorRate=0.2,
            saturation=0.7,
            requestRate=400.0,
            ts="2026-07-12T00:01:00Z",
        ),
        RegionSignal(
            regionId="eu-lon-1",
            service="ledger",
            healthScore=0.40,
            latencyP95Ms=750.0,
            errorRate=0.18,
            saturation=0.68,
            requestRate=350.0,
            ts="2026-07-12T00:01:20Z",
        ),
    ]


@pytest.fixture
def healthy_snapshot(regions, healthy_signals, slos) -> ObservabilitySnapshot:
    return ObservabilitySnapshot(
        regions=regions,
        signals=healthy_signals,
        slos=slos,
        capturedAt="2026-07-12T00:00:30Z",
    )


@pytest.fixture
def degraded_snapshot(regions, degraded_signals, slos) -> ObservabilitySnapshot:
    return ObservabilitySnapshot(
        regions=regions,
        signals=degraded_signals,
        slos=slos,
        capturedAt="2026-07-12T00:01:30Z",
    )
