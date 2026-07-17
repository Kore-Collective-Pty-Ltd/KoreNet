"""Strawberry GraphQL schema for Data Quality Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import DataQualityEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class FreshnessType:
    dataset: str
    age_minutes: float
    staleness_ratio: float
    stale: bool
    severity: str


@strawberry.type
class ColumnQualityType:
    dataset: str
    column: str
    null_ratio: float
    dup_ratio: float
    state: str
    severity: str


@strawberry.type
class DataQualityReportType:
    correlation_id: str
    dataset_count: int
    all_healthy: bool
    freshness: List[FreshnessType]
    column_quality: List[ColumnQualityType]


@strawberry.type
class Query:
    @strawberry.field
    async def data_quality_report(self) -> DataQualityReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = DataQualityEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return DataQualityReportType(
            correlation_id=report.correlation_id,
            dataset_count=report.dataset_count,
            all_healthy=report.all_healthy,
            freshness=[
                FreshnessType(
                    dataset=f.dataset,
                    age_minutes=float(f.age_minutes),
                    staleness_ratio=float(f.staleness_ratio),
                    stale=f.stale,
                    severity=f.severity.value,
                )
                for f in report.freshness
            ],
            column_quality=[
                ColumnQualityType(
                    dataset=c.dataset,
                    column=c.column,
                    null_ratio=float(c.null_ratio),
                    dup_ratio=float(c.dup_ratio),
                    state=c.state.value,
                    severity=c.severity.value,
                )
                for c in report.column_quality
            ],
        )


schema = strawberry.Schema(query=Query)
