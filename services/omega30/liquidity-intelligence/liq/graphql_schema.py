"""Strawberry GraphQL schema for Liquidity Risk Intelligence."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import LiquidityEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class PositionFindingType:
    entity: str
    currency: str
    status: str
    lcr: str
    nsfr: str
    intraday_headroom: str
    hqla_shortfall: str
    funding_gap: str
    breaches: List[str]
    watches: List[str]


@strawberry.type
class LiquidityReportType:
    correlation_id: str
    position_count: int
    all_healthy: bool
    breach_count: int
    watch_count: int
    worst_lcr: str
    worst_nsfr: str
    findings: List[PositionFindingType]


@strawberry.type
class Query:
    @strawberry.field
    async def liquidity_report(self) -> LiquidityReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = LiquidityEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return LiquidityReportType(
            correlation_id=report.correlation_id,
            position_count=report.position_count,
            all_healthy=report.all_healthy,
            breach_count=report.breach_count,
            watch_count=report.watch_count,
            worst_lcr=report.worst_lcr,
            worst_nsfr=report.worst_nsfr,
            findings=[
                PositionFindingType(
                    entity=f.entity,
                    currency=f.currency,
                    status=f.status.value,
                    lcr=f.lcr,
                    nsfr=f.nsfr,
                    intraday_headroom=f.intraday_headroom,
                    hqla_shortfall=f.hqla_shortfall,
                    funding_gap=f.funding_gap,
                    breaches=f.breaches,
                    watches=f.watches,
                )
                for f in report.findings
            ],
        )


schema = strawberry.Schema(query=Query)
