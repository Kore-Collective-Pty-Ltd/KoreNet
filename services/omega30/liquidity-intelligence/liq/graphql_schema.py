"""Strawberry GraphQL schema for Liquidity Risk Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import LiqEngine
from .positions import PositionsClient
from .security import LickSigner, new_correlation_id


@strawberry.type
class FindingHitType:
    finding: str
    weight: int
    detail: str


@strawberry.type
class CurrencyAlertType:
    currency: str
    status: str
    score: int
    flow_count: int
    lcr: float
    nsfr: float
    projected_buffer: float
    min_buffer: float
    peak_usage: float
    net_outflow_total: float
    findings: List[FindingHitType]


@strawberry.type
class LiqReportType:
    correlation_id: str
    bucket_count: int
    clear: bool
    alert_count: int
    monitor_count: int
    buckets: List[CurrencyAlertType]


@strawberry.type
class Query:
    @strawberry.field
    async def liq_report(self) -> LiqReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = LiqEngine(settings, signer)
        upstream = PositionsClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return LiqReportType(
            correlation_id=report.correlation_id,
            bucket_count=report.bucket_count,
            clear=report.clear,
            alert_count=report.alert_count,
            monitor_count=report.monitor_count,
            buckets=[
                CurrencyAlertType(
                    currency=b.currency,
                    status=b.status.value,
                    score=b.score,
                    flow_count=b.flow_count,
                    lcr=float(b.lcr),
                    nsfr=float(b.nsfr),
                    projected_buffer=float(b.projected_buffer),
                    min_buffer=float(b.min_buffer),
                    peak_usage=float(b.peak_usage),
                    net_outflow_total=float(b.net_outflow_total),
                    findings=[
                        FindingHitType(
                            finding=f.finding, weight=f.weight, detail=f.detail
                        )
                        for f in b.findings
                    ],
                )
                for b in report.buckets
            ],
        )


schema = strawberry.Schema(query=Query)
