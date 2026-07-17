"""Shared fixtures for Data Quality Intelligence tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("DQ_LICK_ALLOW_DEV_KEY", "true")

from dq.config import Settings  # noqa: E402
from dq.models import ColumnStat, Dataset, ExpectedColumn  # noqa: E402
from dq.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def datasets():
    return [
        # HEALTHY: fresh, complete, on-volume, no dupes, schema matches.
        Dataset(
            name="customers",
            namespace="crm",
            rowCount=10000,
            expectedRowCount=10000,
            lastUpdatedMinutesAgo=10,
            freshnessSlaMinutes=60,
            duplicateCount=0,
            columns=[
                ColumnStat(name="id", type="int", nullCount=0),
                ColumnStat(name="email", type="string", nullCount=5),
            ],
            expectedColumns=[
                ExpectedColumn(name="id", type="int", required=True),
                ExpectedColumn(name="email", type="string", required=True),
            ],
        ),
        # FAILING: stale, missing required column, high nulls, volume low.
        Dataset(
            name="orders",
            namespace="sales",
            rowCount=4000,
            expectedRowCount=10000,
            lastUpdatedMinutesAgo=600,
            freshnessSlaMinutes=60,
            duplicateCount=400,
            columns=[
                ColumnStat(name="id", type="int", nullCount=800),
            ],
            expectedColumns=[
                ExpectedColumn(name="id", type="int", required=True),
                ExpectedColumn(name="amount", type="decimal", required=True),
            ],
        ),
        # DEGRADED: schema type change + minor nulls, otherwise ok.
        Dataset(
            name="events",
            namespace="telemetry",
            rowCount=50000,
            expectedRowCount=50000,
            lastUpdatedMinutesAgo=20,
            freshnessSlaMinutes=60,
            duplicateCount=0,
            columns=[
                ColumnStat(name="ts", type="string", nullCount=0),
                ColumnStat(name="kind", type="string", nullCount=100),
            ],
            expectedColumns=[
                ExpectedColumn(name="ts", type="timestamp", required=True),
                ExpectedColumn(name="kind", type="string", required=True),
            ],
        ),
    ]
