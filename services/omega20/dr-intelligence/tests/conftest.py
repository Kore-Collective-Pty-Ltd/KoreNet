"""Shared pytest fixtures for the DR Readiness Intelligence test suite."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import List

import pytest

os.environ.setdefault("DR_LICK_ALLOW_DEV_KEY", "true")

from dr.config import Settings  # noqa: E402
from dr.models import ProtectedResource  # noqa: E402
from dr.security import LickSigner  # noqa: E402

# Deterministic reference clock for every readiness computation in the suite.
NOW = datetime(2026, 1, 15, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture()
def now() -> datetime:
    return NOW


@pytest.fixture()
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture()
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


def _hours(count: int) -> timedelta:
    return timedelta(hours=count)


def _days(count: int) -> timedelta:
    return timedelta(days=count)


@pytest.fixture()
def resource_prod_db() -> ProtectedResource:
    """Tier-1, perfectly protected -> HEALTHY, no gaps."""

    return ProtectedResource(
        resourceName="prod-db",
        tier="tier1",
        lastBackupAt=NOW - _hours(2),
        backupFrequencyHours=6,
        rpoTargetMinutes=180,
        rtoTargetMinutes=60,
        lastRestoreDrillAt=NOW - _days(30),
        replicaRegion="eu-west-1",
        retentionDays=35,
        retentionRequiredDays=30,
    )


@pytest.fixture()
def resource_search_index() -> ProtectedResource:
    """Standard tier, degraded across several dimensions."""

    return ProtectedResource(
        resourceName="search-index",
        tier="tier3",
        lastBackupAt=NOW - _hours(18),
        backupFrequencyHours=12,
        rpoTargetMinutes=720,
        rtoTargetMinutes=480,
        lastRestoreDrillAt=NOW - _days(135),
        replicaRegion=None,
        retentionDays=30,
        retentionRequiredDays=30,
    )


@pytest.fixture()
def resource_batch_archive() -> ProtectedResource:
    """Tier-1, failing across the board."""

    return ProtectedResource(
        resourceName="batch-archive",
        tier="tier1",
        lastBackupAt=NOW - _hours(30),
        backupFrequencyHours=6,
        rpoTargetMinutes=60,
        rtoTargetMinutes=120,
        lastRestoreDrillAt=None,
        replicaRegion=None,
        retentionDays=3,
        retentionRequiredDays=30,
    )


@pytest.fixture()
def resource_cache_store() -> ProtectedResource:
    """Standard tier, degraded only on backup freshness."""

    return ProtectedResource(
        resourceName="cache-store",
        tier="tier3",
        lastBackupAt=NOW - _hours(9),
        backupFrequencyHours=6,
        rpoTargetMinutes=720,
        rtoTargetMinutes=300,
        lastRestoreDrillAt=NOW - _days(45),
        replicaRegion="us-east-1",
        retentionDays=60,
        retentionRequiredDays=30,
    )


@pytest.fixture()
def all_resources(
    resource_prod_db: ProtectedResource,
    resource_search_index: ProtectedResource,
    resource_batch_archive: ProtectedResource,
    resource_cache_store: ProtectedResource,
) -> List[ProtectedResource]:
    return [
        resource_prod_db,
        resource_search_index,
        resource_batch_archive,
        resource_cache_store,
    ]
