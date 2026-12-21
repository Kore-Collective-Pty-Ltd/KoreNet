"""Shared pytest fixtures for Corridor Performance Intelligence tests."""

from __future__ import annotations

import os
from decimal import Decimal

import pytest

os.environ.setdefault("COR_LICK_ALLOW_DEV_KEY", "true")
os.environ.setdefault("COR_AUTH_ENFORCE", "false")

from corridor.config import Settings  # noqa: E402
from corridor.engine import CorridorEngine  # noqa: E402
from corridor.models import Corridor, CorridorSnapshot  # noqa: E402
from corridor.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings()


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def engine(settings: Settings, signer: LickSigner) -> CorridorEngine:
    return CorridorEngine(settings, signer)


@pytest.fixture()
def c_healthy() -> Corridor:
    return Corridor(
        corridor_id="cor-healthy",
        source="ZA",
        destination="US",
        currency_pair="ZAR/USD",
        rail="SWIFT",
        total=1000,
        successes=1000,
        failures=0,
        p50_ms=1000,
        p95_ms=1000,
        p99_ms=1000,
        avg_cost_ratio=Decimal("0.005"),
        fx_spread_bps=Decimal("10"),
    )


@pytest.fixture()
def c_lat() -> Corridor:
    """Same route as c_healthy but a latency SLA breach -> FAILING."""
    return Corridor(
        corridor_id="cor-latency",
        source="ZA",
        destination="US",
        currency_pair="ZAR/USD",
        rail="CORRESPONDENT",
        total=1000,
        successes=1000,
        failures=0,
        p50_ms=3000,
        p95_ms=8000,
        p99_ms=9000,
        avg_cost_ratio=Decimal("0.005"),
        fx_spread_bps=Decimal("10"),
    )


@pytest.fixture()
def c_succ() -> Corridor:
    """Success-rate SLA miss -> FAILING (reroute)."""
    return Corridor(
        corridor_id="cor-success",
        source="NG",
        destination="GB",
        currency_pair="NGN/GBP",
        rail="SWIFT",
        total=100,
        successes=90,
        failures=10,
        p50_ms=800,
        p95_ms=1000,
        p99_ms=1200,
        avg_cost_ratio=Decimal("0.005"),
        fx_spread_bps=Decimal("10"),
    )


@pytest.fixture()
def c_cost() -> Corridor:
    """Cost ceiling breach -> DEGRADED (renegotiate)."""
    return Corridor(
        corridor_id="cor-cost",
        source="KE",
        destination="US",
        currency_pair="KES/USD",
        rail="SWIFT",
        total=1000,
        successes=1000,
        failures=0,
        p50_ms=800,
        p95_ms=1000,
        p99_ms=1200,
        avg_cost_ratio=Decimal("0.05"),
        fx_spread_bps=Decimal("10"),
    )


@pytest.fixture()
def c_throttle() -> Corridor:
    """Elevated tail-latency variance -> DEGRADED (throttle)."""
    return Corridor(
        corridor_id="cor-throttle",
        source="ZA",
        destination="EU",
        currency_pair="ZAR/EUR",
        rail="SEPA",
        total=1000,
        successes=1000,
        failures=0,
        p50_ms=500,
        p95_ms=1500,
        p99_ms=4000,
        avg_cost_ratio=Decimal("0.005"),
        fx_spread_bps=Decimal("10"),
    )


@pytest.fixture()
def snapshot(
    c_healthy: Corridor,
    c_lat: Corridor,
    c_succ: Corridor,
    c_cost: Corridor,
    c_throttle: Corridor,
) -> CorridorSnapshot:
    return CorridorSnapshot(corridors=[c_healthy, c_lat, c_succ, c_cost, c_throttle])
