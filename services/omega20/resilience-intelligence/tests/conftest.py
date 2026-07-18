"""Shared pytest fixtures for the resilience-intelligence service."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("RES2_LICK_ALLOW_DEV_KEY", "true")

from res2.config import Settings  # noqa: E402
from res2.models import ResilienceSnapshot, ServiceNode, ServiceTier  # noqa: E402
from res2.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings(
        lick_allow_dev_key=True,
        blast_radius_warn_fraction=0.25,
        blast_radius_critical_fraction=0.50,
        min_replicas_for_redundancy=2,
        default_drill_sla_days=90,
    )


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def snapshot() -> ResilienceSnapshot:
    # 7-node graph exercising SPOF, HIGH_BLAST_RADIUS, DRILL_STALE, and OK.
    return ResilienceSnapshot(
        generated_at=datetime.now(timezone.utc),
        nodes=[
            # Redundant but high fan-in => HIGH_BLAST_RADIUS.
            ServiceNode(
                name="database",
                tier=ServiceTier.CRITICAL,
                dependencies=[],
                replicas=3,
                has_pdb=True,
                last_drill_days_ago=10,
                drill_sla_days=90,
            ),
            # Not redundant with dependents => SPOF.
            ServiceNode(
                name="gateway",
                tier=ServiceTier.CRITICAL,
                dependencies=[],
                replicas=1,
                has_pdb=False,
                last_drill_days_ago=10,
                drill_sla_days=90,
            ),
            ServiceNode(
                name="api",
                tier=ServiceTier.STANDARD,
                dependencies=["database", "gateway"],
                replicas=3,
                has_pdb=True,
                last_drill_days_ago=10,
            ),
            ServiceNode(
                name="worker",
                tier=ServiceTier.STANDARD,
                dependencies=["database"],
                replicas=1,
                has_pdb=False,
                last_drill_days_ago=10,
            ),
            ServiceNode(
                name="portal",
                tier=ServiceTier.STANDARD,
                dependencies=["api"],
                replicas=2,
                has_pdb=True,
                last_drill_days_ago=10,
            ),
            ServiceNode(
                name="cache",
                tier=ServiceTier.BEST_EFFORT,
                dependencies=[],
                replicas=3,
                has_pdb=True,
                last_drill_days_ago=5,
            ),
            # Never drilled => DRILL_STALE.
            ServiceNode(
                name="legacy",
                tier=ServiceTier.BEST_EFFORT,
                dependencies=[],
                replicas=2,
                has_pdb=True,
                last_drill_days_ago=None,
            ),
        ],
    )
