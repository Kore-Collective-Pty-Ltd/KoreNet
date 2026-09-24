"""Shared pytest fixtures for the Incident Pattern Intelligence test suite.

Builds a deterministic incident history spanning five clusters with exact, known MTTR
metrics so the engine's decimal arithmetic and pattern detection can be asserted
precisely.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import List

import pytest

os.environ.setdefault("IPI_LICK_ALLOW_DEV_KEY", "true")

from ipi.config import Settings  # noqa: E402
from ipi.models import Incident, IncidentHistory, Severity  # noqa: E402
from ipi.security import LickSigner  # noqa: E402

_BASE = datetime(2026, 1, 10, 0, 0, 0, tzinfo=timezone.utc)


def _iso(hour: int, minute: int = 0) -> str:
    return (_BASE + timedelta(hours=hour, minutes=minute)).isoformat()


@pytest.fixture()
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture()
def incidents() -> List[Incident]:
    """Thirteen incidents across five deterministic clusters."""

    records: List[Incident] = []

    # Cluster A: payments::gateway-timeout, 3 x HIGH, no runbook.
    # MTTR 60 / 180 / 200 -> mean 146.6667, driver 440.0001, WORSENING, FAILING.
    records.append(
        Incident(
            id="a1",
            service="payments",
            category="gateway-timeout",
            severity=Severity.HIGH,
            startedAt=_iso(1),
            resolvedAt=_iso(2),
            runbookLinked=False,
        )
    )
    records.append(
        Incident(
            id="a2",
            service="payments",
            category="gateway-timeout",
            severity=Severity.HIGH,
            startedAt=_iso(3),
            resolvedAt=_iso(6),
            runbookLinked=False,
        )
    )
    records.append(
        Incident(
            id="a3",
            service="payments",
            category="gateway-timeout",
            severity=Severity.HIGH,
            startedAt=_iso(7),
            resolvedAt=_iso(10, 20),
            runbookLinked=False,
        )
    )

    # Cluster B: search::index-corruption, 5 x LOW, one runbook.
    # MTTR 10 each -> mean 10.0000, driver 50.0000, STABLE, FAILING, alert-noise.
    for index in range(5):
        records.append(
            Incident(
                id=f"b{index + 1}",
                service="search",
                category="index-corruption",
                severity=Severity.LOW,
                startedAt=_iso(12 + index),
                resolvedAt=_iso(12 + index, 10),
                runbookLinked=index == 0,
            )
        )

    # Cluster C: ledger::sync-lag, 2 x MEDIUM, runbook linked.
    # MTTR 300 each -> mean 300.0000, driver 600.0000, STABLE, DEGRADED, regression.
    for index in range(2):
        records.append(
            Incident(
                id=f"c{index + 1}",
                service="ledger",
                category="sync-lag",
                severity=Severity.MEDIUM,
                startedAt=_iso(1 + index * 6),
                resolvedAt=_iso(6 + index * 6),
                runbookLinked=True,
            )
        )

    # Cluster D: auth::token-expiry, 2 x MEDIUM, no runbook.
    # MTTR 30 each -> mean 30.0000, driver 60.0000, DEGRADED, no-runbook.
    for index in range(2):
        records.append(
            Incident(
                id=f"d{index + 1}",
                service="auth",
                category="token-expiry",
                severity=Severity.MEDIUM,
                startedAt=_iso(2 + index * 4),
                resolvedAt=_iso(2 + index * 4, 30),
                runbookLinked=False,
            )
        )

    # Cluster E: cache::eviction-storm, 1 x HIGH, unresolved (open).
    records.append(
        Incident(
            id="e1",
            service="cache",
            category="eviction-storm",
            severity=Severity.HIGH,
            startedAt=_iso(4),
            resolvedAt=None,
            runbookLinked=False,
        )
    )

    return records


@pytest.fixture()
def history(incidents: List[Incident]) -> IncidentHistory:
    return IncidentHistory(
        captured_at=_iso(24),
        source="ipi-test-fixture",
        incidents=incidents,
    )
