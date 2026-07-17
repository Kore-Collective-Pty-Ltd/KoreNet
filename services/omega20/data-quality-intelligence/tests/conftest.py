"""Shared fixtures for Data Quality Intelligence tests."""

from __future__ import annotations

import os
from datetime import datetime

import pytest

os.environ.setdefault("DQ_LICK_ALLOW_DEV_KEY", "true")

from dq.config import Settings  # noqa: E402
from dq.models import ColumnProfile, DatasetProfile  # noqa: E402
from dq.security import LickSigner  # noqa: E402

_AS_OF = datetime(2026, 7, 17, 12, 0, 0)


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def datasets():
    return [
        # Stale (3x SLA) + incomplete (0.90) + null anomaly + dup anomaly + drift.
        DatasetProfile(
            dataset="orders",
            source="warehouse",
            rowCount=900,
            expectedRowCount=1000,
            lastUpdated=datetime(2026, 7, 17, 9, 0, 0),  # 180m old
            asOf=_AS_OF,
            expectedIntervalMinutes=60,
            columns=[
                ColumnProfile(
                    name="id",
                    dtype="int",
                    totalCount=900,
                    nullCount=0,
                    distinctCount=800,  # dup_ratio = 0.111 -> CRITICAL
                    isKey=True,
                ),
                ColumnProfile(
                    name="email",
                    dtype="string",
                    totalCount=900,
                    nullCount=200,  # null_ratio 0.222 -> HIGH
                    distinctCount=700,
                ),
                ColumnProfile(
                    name="amount",
                    dtype="string",
                    expectedDtype="decimal",  # schema drift
                    totalCount=900,
                    nullCount=0,
                    distinctCount=500,
                ),
            ],
        ),
        # Healthy: fresh, complete, no anomalies, no drift.
        DatasetProfile(
            dataset="customers",
            source="warehouse",
            rowCount=500,
            expectedRowCount=500,
            lastUpdated=datetime(2026, 7, 17, 11, 50, 0),  # 10m old
            asOf=_AS_OF,
            expectedIntervalMinutes=1440,
            columns=[
                ColumnProfile(
                    name="id",
                    dtype="int",
                    totalCount=500,
                    nullCount=0,
                    distinctCount=500,
                    isKey=True,
                ),
                ColumnProfile(
                    name="name",
                    dtype="string",
                    totalCount=500,
                    nullCount=0,
                    distinctCount=480,
                ),
            ],
        ),
    ]
