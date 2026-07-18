"""Shared fixtures for Data Quality Intelligence tests."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest

os.environ.setdefault("DQ_LICK_ALLOW_DEV_KEY", "true")

from dq.config import Settings  # noqa: E402
from dq.models import ColumnProfile, DatasetProfile  # noqa: E402
from dq.security import LickSigner  # noqa: E402


def _now() -> datetime:
    return datetime.now(timezone.utc)


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def datasets():
    return [
        # STALE: age (~200 min) exceeds a 60-min SLA -> FRESHNESS HIGH -> FAILING.
        DatasetProfile(
            name="orders",
            domain="sales",
            rowCount=1000,
            duplicateCount=0,
            lastUpdated=_now() - timedelta(minutes=200),
            freshnessSlaMinutes=60,
            columns=[
                ColumnProfile(name="id", nullCount=0, dataType="int"),
                ColumnProfile(name="total", nullCount=0, dataType="decimal"),
            ],
        ),
        # DUPLICATES: 50/1000 = 5% >= 2% ceiling -> DUPLICATE_ANOMALY HIGH -> FAILING.
        DatasetProfile(
            name="customers",
            domain="crm",
            rowCount=1000,
            duplicateCount=50,
            lastUpdated=_now(),
            freshnessSlaMinutes=1440,
            columns=[ColumnProfile(name="id", nullCount=0, dataType="int")],
        ),
        # SCHEMA DRIFT: id type int->string, added column "phone".
        DatasetProfile(
            name="accounts",
            domain="crm",
            rowCount=500,
            duplicateCount=0,
            lastUpdated=_now(),
            freshnessSlaMinutes=1440,
            columns=[
                ColumnProfile(name="id", nullCount=0, dataType="string"),
                ColumnProfile(name="email", nullCount=0, dataType="string"),
                ColumnProfile(name="phone", nullCount=0, dataType="string"),
            ],
            expectedSchema={"id": "int", "email": "string"},
        ),
        # INCOMPLETE + high nulls: completeness 95% < 98% floor (COMPLETENESS HIGH),
        # null ratio 10% = 2x ceiling (NULL_ANOMALY HIGH) -> FAILING.
        DatasetProfile(
            name="ledger",
            domain="finance",
            rowCount=1000,
            duplicateCount=0,
            lastUpdated=_now(),
            freshnessSlaMinutes=1440,
            columns=[
                ColumnProfile(name="entry", nullCount=0, dataType="int"),
                ColumnProfile(name="memo", nullCount=100, dataType="string"),
            ],
        ),
        # HEALTHY: fresh, complete, no dups, no drift.
        DatasetProfile(
            name="regions",
            domain="reference",
            rowCount=100,
            duplicateCount=0,
            lastUpdated=_now(),
            freshnessSlaMinutes=1440,
            columns=[ColumnProfile(name="code", nullCount=0, dataType="string")],
        ),
    ]


@pytest.fixture
def healthy_dataset():
    return DatasetProfile(
        name="currencies",
        domain="reference",
        rowCount=200,
        duplicateCount=0,
        lastUpdated=_now(),
        freshnessSlaMinutes=1440,
        columns=[ColumnProfile(name="code", nullCount=0, dataType="string")],
    )
