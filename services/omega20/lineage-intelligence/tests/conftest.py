"""Shared pytest fixtures for the Data Lineage Intelligence test suite."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import List

import pytest

os.environ.setdefault("LIN_LICK_ALLOW_DEV_KEY", "true")

from lin.config import Settings  # noqa: E402
from lin.models import DataAsset, LineageEdge, LineageInventory  # noqa: E402
from lin.security import LickSigner  # noqa: E402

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


@pytest.fixture()
def assets() -> List[DataAsset]:
    fresh = NOW - timedelta(hours=2)
    stale = NOW - timedelta(hours=200)
    return [
        DataAsset(
            asset_id="raw_feed",
            name="Raw Feed",
            asset_type="source",
            documented=True,
            last_updated_at=fresh,
        ),
        DataAsset(
            asset_id="staging",
            name="Staging",
            asset_type="table",
            documented=True,
            last_updated_at=fresh,
        ),
        DataAsset(
            asset_id="mart_sales",
            name="Sales Mart",
            asset_type="dataset",
            documented=True,
            last_updated_at=fresh,
        ),
        DataAsset(
            asset_id="mart_ops",
            name="Ops Mart",
            asset_type="dataset",
            documented=False,
            last_updated_at=fresh,
        ),
        DataAsset(
            asset_id="mart_risk",
            name="Risk Mart",
            asset_type="dataset",
            documented=True,
            last_updated_at=stale,
        ),
        DataAsset(
            asset_id="exec_report",
            name="Exec Report",
            asset_type="report",
            documented=True,
            last_updated_at=fresh,
        ),
        DataAsset(
            asset_id="legacy_orphan",
            name="Legacy Orphan",
            asset_type="table",
            documented=False,
            last_updated_at=stale,
        ),
        DataAsset(
            asset_id="ghost_view",
            name="Ghost View",
            asset_type="view",
            documented=True,
            last_updated_at=fresh,
        ),
        DataAsset(
            asset_id="audit_extract",
            name="Audit Extract",
            asset_type="export",
            documented=True,
            last_updated_at=fresh,
        ),
    ]


@pytest.fixture()
def edges() -> List[LineageEdge]:
    return [
        LineageEdge(upstream="raw_feed", downstream="staging"),
        LineageEdge(upstream="staging", downstream="mart_sales"),
        LineageEdge(upstream="staging", downstream="mart_ops"),
        LineageEdge(upstream="staging", downstream="mart_risk"),
        LineageEdge(upstream="mart_sales", downstream="exec_report"),
        LineageEdge(upstream="mart_ops", downstream="exec_report"),
        LineageEdge(upstream="mart_risk", downstream="exec_report"),
        LineageEdge(upstream="deleted_src", downstream="ghost_view"),
        LineageEdge(upstream="ghost_view", downstream="audit_extract"),
    ]


@pytest.fixture()
def inventory(assets: List[DataAsset], edges: List[LineageEdge]) -> LineageInventory:
    return LineageInventory(source="unit-test", assets=assets, edges=edges)


@pytest.fixture()
def healthy_inventory() -> LineageInventory:
    fresh = NOW - timedelta(hours=1)
    healthy_assets = [
        DataAsset(
            asset_id="clean_source",
            name="Clean Source",
            asset_type="source",
            documented=True,
            last_updated_at=fresh,
        ),
        DataAsset(
            asset_id="clean_report",
            name="Clean Report",
            asset_type="report",
            documented=True,
            last_updated_at=fresh,
        ),
    ]
    healthy_edges = [
        LineageEdge(upstream="clean_source", downstream="clean_report"),
    ]
    return LineageInventory(
        source="unit-test-healthy",
        assets=healthy_assets,
        edges=healthy_edges,
    )
