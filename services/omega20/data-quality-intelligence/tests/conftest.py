"""Shared fixtures for Data Quality Intelligence tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("DQ_LICK_ALLOW_DEV_KEY", "true")

from dq.config import Settings  # noqa: E402
from dq.models import ColumnProfile, DatasetProfile  # noqa: E402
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
        # HEALTHY: fresh, complete, unique, no drift.
        DatasetProfile(
            name="customers",
            source="warehouse",
            rowCount=1000,
            ageHours=2.0,
            freshnessSlaHours=24.0,
            columns=[
                ColumnProfile(
                    name="id",
                    rowCount=1000,
                    nullCount=0,
                    duplicateCount=0,
                    dtype="int",
                    expectedDtype="int",
                    baselineNullFraction=0.0,
                ),
                ColumnProfile(
                    name="email",
                    rowCount=1000,
                    nullCount=5,
                    duplicateCount=2,
                    dtype="string",
                    expectedDtype="string",
                    baselineNullFraction=0.005,
                ),
            ],
        ),
        # STALE + INCOMPLETE + DUPLICATE + SCHEMA_DRIFT + NULL_SPIKE.
        DatasetProfile(
            name="transactions",
            source="stream",
            rowCount=1000,
            ageHours=48.0,
            freshnessSlaHours=24.0,
            columns=[
                ColumnProfile(
                    name="amount",
                    rowCount=1000,
                    nullCount=100,  # completeness 0.90 < floor 0.98 -> INCOMPLETE
                    duplicateCount=0,
                    dtype="string",  # != expected "decimal" -> SCHEMA_DRIFT (wins)
                    expectedDtype="decimal",
                    baselineNullFraction=0.01,
                ),
                ColumnProfile(
                    name="ref",
                    rowCount=1000,
                    nullCount=0,
                    duplicateCount=50,  # 0.05 >= ceiling 0.01 -> DUPLICATE
                    dtype="string",
                    expectedDtype="string",
                    baselineNullFraction=0.0,
                ),
                ColumnProfile(
                    name="status",
                    rowCount=1000,
                    nullCount=150,  # null 0.15 vs baseline 0.0 -> NULL_SPIKE
                    duplicateCount=0,
                    dtype="string",
                    expectedDtype="string",
                    baselineNullFraction=0.0,
                ),
            ],
        ),
    ]
