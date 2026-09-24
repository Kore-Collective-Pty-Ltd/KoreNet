"""Strawberry GraphQL schema for Counterparty Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import CounterpartyEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class CounterpartyRiskType:
    name: str
    status: str
    score: int
    exposure: float
    limit: float
    utilisation: float
    rating: str
    exposure_share: float


@strawberry.type
class ConcentrationType:
    total_exposure: float
    hhi: float
    single_name_share: float
    single_name_counterparty: str
    top_n_share: float
    hhi_breach: bool
    single_name_breach: bool
    top_n_breach: bool


@strawberry.type
class CounterpartyReportType:
    correlation_id: str
    counterparty_count: int
    clear: bool
    alert_count: int
    monitor_count: int
    concentration: ConcentrationType
    counterparties: List[CounterpartyRiskType]


@strawberry.type
class Query:
    @strawberry.field
    async def counterparty_report(self) -> CounterpartyReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = CounterpartyEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        c = report.concentration
        return CounterpartyReportType(
            correlation_id=report.correlation_id,
            counterparty_count=report.counterparty_count,
            clear=report.clear,
            alert_count=report.alert_count,
            monitor_count=report.monitor_count,
            concentration=ConcentrationType(
                total_exposure=float(c.total_exposure),
                hhi=float(c.hhi),
                single_name_share=float(c.single_name_share),
                single_name_counterparty=c.single_name_counterparty,
                top_n_share=float(c.top_n_share),
                hhi_breach=c.hhi_breach,
                single_name_breach=c.single_name_breach,
                top_n_breach=c.top_n_breach,
            ),
            counterparties=[
                CounterpartyRiskType(
                    name=r.name,
                    status=r.status.value,
                    score=r.score,
                    exposure=float(r.exposure),
                    limit=float(r.limit),
                    utilisation=float(r.utilisation),
                    rating=r.rating,
                    exposure_share=float(r.exposure_share),
                )
                for r in report.counterparties
            ],
        )


schema = strawberry.Schema(query=Query)
