"""Strawberry GraphQL schema for Data Quality Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import QualityEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class DatasetQualityType:
    dataset: str
    domain: str
    row_count: int
    freshness_state: str
    completeness: float
    null_ratio: float
    duplicate_ratio: float
    state: str


@strawberry.type
class QualityReportType:
    correlation_id: str
    dataset_count: int
    all_datasets_healthy: bool
    failing_count: int
    datasets: List[DatasetQualityType]


@strawberry.type
class Query:
    @strawberry.field
    async def quality_report(self) -> QualityReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = QualityEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return QualityReportType(
            correlation_id=report.correlation_id,
            dataset_count=report.dataset_count,
            all_datasets_healthy=report.all_datasets_healthy,
            failing_count=report.failing_count,
            datasets=[
                DatasetQualityType(
                    dataset=d.dataset,
                    domain=d.domain,
                    row_count=d.row_count,
                    freshness_state=d.freshness_state.value,
                    completeness=float(d.completeness),
                    null_ratio=float(d.null_ratio),
                    duplicate_ratio=float(d.duplicate_ratio),
                    state=d.state.value,
                )
                for d in report.datasets
            ],
        )


schema = strawberry.Schema(query=Query)
