"""Shared pytest fixtures for the Observability Coverage Intelligence tests."""

from __future__ import annotations

import os
from typing import List

import pytest

os.environ.setdefault("OBS_LICK_ALLOW_DEV_KEY", "true")

from obs.config import Settings  # noqa: E402
from obs.models import ObservabilityEntity  # noqa: E402
from obs.security import LickSigner  # noqa: E402


@pytest.fixture()
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def entities() -> List[ObservabilityEntity]:
    """A deterministic four-entity estate exercising every code path.

    * ``checkout-api``  — tier1, SLO-linked, all six signals present → 1.0000 HEALTHY.
    * ``search-svc``    — 3 core pillars + probe, no alert/dashboard  → 0.7500 DEGRADED.
    * ``batch-worker``  — tier1, metrics+logs only                    → 0.4500 FAILING.
    * ``orphan-svc``    — no telemetry but alert+dashboard wired       → 0.2500 FAILING.
    """

    return [
        ObservabilityEntity(
            entity_name="checkout-api",
            entity_type="service",
            tier="tier1",
            has_traces=True,
            has_metrics=True,
            has_logs=True,
            has_health_probe=True,
            has_dashboard=True,
            has_alert_rule=True,
            slo_linked=True,
        ),
        ObservabilityEntity(
            entity_name="search-svc",
            entity_type="service",
            tier="standard",
            has_traces=True,
            has_metrics=True,
            has_logs=True,
            has_health_probe=True,
            has_dashboard=False,
            has_alert_rule=False,
            slo_linked=False,
        ),
        ObservabilityEntity(
            entity_name="batch-worker",
            entity_type="worker",
            tier="tier1",
            has_traces=False,
            has_metrics=True,
            has_logs=True,
            has_health_probe=False,
            has_dashboard=False,
            has_alert_rule=False,
            slo_linked=False,
        ),
        ObservabilityEntity(
            entity_name="orphan-svc",
            entity_type="service",
            tier="standard",
            has_traces=False,
            has_metrics=False,
            has_logs=False,
            has_health_probe=False,
            has_dashboard=True,
            has_alert_rule=True,
            slo_linked=False,
        ),
    ]
