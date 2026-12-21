"""Strawberry GraphQL schema for ASF (lazy-imported by app.py).

Kept isolated so a strawberry/pydantic environment skew never breaks the core
REST service or the test suite — app.py imports this module inside a try/except.
"""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .config import get_settings
from .engine import FactoryEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class PipelineHealthType:
    name: str
    total_runs: int
    success_rate: float
    failure_rate: float
    mean_duration_seconds: float
    status: str


@strawberry.type
class FlakyTestType:
    name: str
    runs: int
    passes: int
    failures: int
    flakiness: float
    classification: str


@strawberry.type
class PrRiskType:
    number: int
    risk_score: float
    band: str
    recommendation: str


@strawberry.type
class DoraType:
    deployment_frequency_per_day: float
    mean_lead_time_seconds: Optional[float]
    change_failure_rate: float
    mean_time_to_restore_seconds: Optional[float]
    overall_band: str


@strawberry.type
class ReadinessType:
    environment: str
    ready: bool
    score: float
    blockers: List[str]


@strawberry.type
class FactoryReportType:
    correlation_id: str
    overall_delivery_health: float
    pipelines: List[PipelineHealthType]
    flaky_tests: List[FlakyTestType]
    pr_risks: List[PrRiskType]
    dora: Optional[DoraType]
    readiness: List[ReadinessType]


@strawberry.type
class Query:
    @strawberry.field
    async def factory_report(
        self, window_days: float = 7.0, environments: Optional[List[str]] = None
    ) -> FactoryReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = FactoryEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id, window_days)
        report = engine.analyze(snapshot, correlation_id, environments)
        return FactoryReportType(
            correlation_id=report.correlation_id,
            overall_delivery_health=report.overall_delivery_health,
            pipelines=[
                PipelineHealthType(
                    name=p.name,
                    total_runs=p.total_runs,
                    success_rate=p.success_rate,
                    failure_rate=p.failure_rate,
                    mean_duration_seconds=p.mean_duration_seconds,
                    status=p.status.value,
                )
                for p in report.pipelines
            ],
            flaky_tests=[
                FlakyTestType(
                    name=f.name,
                    runs=f.runs,
                    passes=f.passes,
                    failures=f.failures,
                    flakiness=f.flakiness,
                    classification=f.classification.value,
                )
                for f in report.flaky_tests
            ],
            pr_risks=[
                PrRiskType(
                    number=r.number,
                    risk_score=r.risk_score,
                    band=r.band.value,
                    recommendation=r.recommendation,
                )
                for r in report.pr_risks
            ],
            dora=(
                DoraType(
                    deployment_frequency_per_day=report.dora.deployment_frequency_per_day,
                    mean_lead_time_seconds=report.dora.mean_lead_time_seconds,
                    change_failure_rate=report.dora.change_failure_rate,
                    mean_time_to_restore_seconds=report.dora.mean_time_to_restore_seconds,
                    overall_band=report.dora.overall_band.value,
                )
                if report.dora
                else None
            ),
            readiness=[
                ReadinessType(
                    environment=r.environment,
                    ready=r.ready,
                    score=r.score,
                    blockers=r.blockers,
                )
                for r in report.readiness
            ],
        )


schema = strawberry.Schema(query=Query)
