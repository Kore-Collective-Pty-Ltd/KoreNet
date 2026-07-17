"""Strawberry GraphQL schema for Data Quality Intelligence (read-only).

Exposes the same analysis as the REST surface: given dataset profiles, return
per-dataset dimension scores + findings. Read-only; no mutations.
"""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .config import get_settings
from .dimensions import analyze_datasets
from .models import ColumnProfile, DataQualitySnapshot, DatasetProfile


@strawberry.type
class ColumnFindingType:
    column: str
    issue: str
    null_fraction: float
    duplicate_fraction: float
    rationale: str


@strawberry.type
class DatasetReportType:
    dataset: str
    source: str
    freshness_state: str
    overall_score: float
    completeness_score: float
    uniqueness_score: float
    validity_score: float
    healthy: bool
    findings: List[ColumnFindingType]


@strawberry.input
class ColumnProfileInput:
    name: str
    row_count: int = 0
    null_count: int = 0
    distinct_count: int = 0
    duplicate_count: int = 0
    dtype: str = ""
    expected_dtype: Optional[str] = None
    baseline_null_fraction: Optional[float] = None


@strawberry.input
class DatasetProfileInput:
    name: str
    source: str = "unknown"
    row_count: int = 0
    age_hours: float = 0.0
    freshness_sla_hours: float = 24.0
    columns: List[ColumnProfileInput] = strawberry.field(default_factory=list)


@strawberry.type
class Query:
    @strawberry.field
    def analyze(self, datasets: List[DatasetProfileInput]) -> List[DatasetReportType]:
        settings = get_settings()
        snapshot = DataQualitySnapshot(
            datasets=[
                DatasetProfile(
                    name=d.name,
                    source=d.source,
                    rowCount=d.row_count,
                    ageHours=d.age_hours,
                    freshnessSlaHours=d.freshness_sla_hours,
                    columns=[
                        ColumnProfile(
                            name=c.name,
                            rowCount=c.row_count,
                            nullCount=c.null_count,
                            distinctCount=c.distinct_count,
                            duplicateCount=c.duplicate_count,
                            dtype=c.dtype,
                            expectedDtype=c.expected_dtype,
                            baselineNullFraction=c.baseline_null_fraction,
                        )
                        for c in d.columns
                    ],
                )
                for d in datasets
            ]
        )
        reports = analyze_datasets(snapshot.datasets, settings)
        return [
            DatasetReportType(
                dataset=r.dataset,
                source=r.source,
                freshness_state=r.freshness_state.value,
                overall_score=float(r.overall_score),
                completeness_score=float(r.completeness_score),
                uniqueness_score=float(r.uniqueness_score),
                validity_score=float(r.validity_score),
                healthy=r.healthy,
                findings=[
                    ColumnFindingType(
                        column=f.column,
                        issue=f.issue.value,
                        null_fraction=float(f.null_fraction),
                        duplicate_fraction=float(f.duplicate_fraction),
                        rationale=f.rationale,
                    )
                    for f in r.findings
                ],
            )
            for r in reports
        ]


schema = strawberry.Schema(query=Query)
