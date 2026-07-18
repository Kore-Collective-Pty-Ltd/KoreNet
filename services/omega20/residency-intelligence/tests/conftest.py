"""Shared fixtures for Residency Intelligence tests."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("RES_LICK_ALLOW_DEV_KEY", "true")

from res.config import Settings  # noqa: E402
from res.models import DataFlow, DataStore, ResidencyPolicy  # noqa: E402
from res.security import LickSigner  # noqa: E402


@pytest.fixture
def settings() -> Settings:
    return Settings(lick_allow_dev_key=True)


@pytest.fixture
def signer(settings: Settings) -> LickSigner:
    return LickSigner(settings)


@pytest.fixture
def policies():
    return [
        # customer: ZA-home, ZA-only, regulated pii+financial, no cross-border.
        ResidencyPolicy(
            dataset="customer",
            allowedRegions=["southafricanorth"],
            homeJurisdiction="ZA",
            allowedReplicationRegions=["southafricanorth", "southafricawest"],
            allowCrossBorder=False,
            sovereigntyClasses=["pii", "financial"],
        ),
        # analytics: ZA or EU allowed, replicate only in westeurope,
        # cross-border permitted, no explicit sovereignty classes.
        ResidencyPolicy(
            dataset="analytics",
            allowedRegions=["southafricanorth", "westeurope"],
            allowedReplicationRegions=["westeurope"],
            allowCrossBorder=True,
        ),
    ]


@pytest.fixture
def stores():
    return [
        # Fully conformant ZA store for the customer dataset.
        DataStore(
            name="ledger-primary",
            dataset="customer",
            kind="postgres",
            region="southafricanorth",
            replicaRegions=["southafricawest"],
            dataClasses=["pii", "financial"],
        ),
        # PII customer store hosted in the US -> sovereignty violation + region.
        DataStore(
            name="cust-cache-us",
            dataset="customer",
            kind="redis",
            region="eastus",
            dataClasses=["pii"],
        ),
        # Analytics store region-OK (EU) but replicating to a disallowed region.
        DataStore(
            name="analytics-eu",
            dataset="analytics",
            kind="blob",
            region="westeurope",
            replicaRegions=["eastus"],
            dataClasses=["telemetry"],
        ),
    ]


@pytest.fixture
def flows():
    return [
        # Intra-ZA flow -> within jurisdiction.
        DataFlow(
            name="intra-za",
            dataset="customer",
            sourceRegion="southafricanorth",
            destRegion="southafricawest",
            dataClasses=["financial"],
        ),
        # Regulated PII export ZA -> US with cross-border disallowed.
        DataFlow(
            name="cust-export-us",
            dataset="customer",
            sourceRegion="southafricanorth",
            destRegion="eastus",
            dataClasses=["pii"],
        ),
        # Non-regulated analytics flow ZA -> EU, cross-border permitted.
        DataFlow(
            name="analytics-eu-flow",
            dataset="analytics",
            sourceRegion="southafricanorth",
            destRegion="westeurope",
            dataClasses=["telemetry"],
        ),
    ]
