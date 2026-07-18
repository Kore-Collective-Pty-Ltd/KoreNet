"""Strawberry GraphQL schema for Data Quality Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import QualityEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class DimensionType:
    dimension: str
    score: float
    status: str
    rationale: str


@strawberry.type
class DatasetQualityType:
    name: str
    namespace: str
    quality_score: float
    status: str
    dimensions: List[DimensionType]


@strawberry.type
class DataQualityReportType:
    correlation_id: str
    dataset_count: int
    all_datasets_healthy: bool
    failing_count: int
    datasets: List[DatasetQualityType]


@strawberry.type
class Query:
    @strawberry.field
    async def quality_report(self) -> DataQualityReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = QualityEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return DataQualityReportType(
            correlation_id=report.correlation_id,
            dataset_count=report.dataset_count,
            all_datasets_healthy=report.all_datasets_healthy,
            failing_count=report.failing_count,
            datasets=[
                DatasetQualityType(
                    name=d.name,
                    namespace=d.namespace,
                    quality_score=float(d.quality_score),
                    status=d.status.value,
                    dimensions=[
                        DimensionType(
                            dimension=r.dimension,
                            score=float(r.score),
                            status=r.status.value,
                            rationale=r.rationale,
                        )
                        for r in [
                            d.freshness,
                            d.completeness,
                            d.volume,
                            d.dedupe,
                            d.schema_check,
                        ]
                    ],
                )
                for d in report.datasets
            ],
        )


schema = strawberry.Schema(query=Query)
