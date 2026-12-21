"""Strawberry GraphQL schema for Treasury Efficiency Intelligence (lazy-imported)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import EfficiencyEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class AccountEfficiencyType:
    name: str
    currency: str
    status: str
    idle_amount: float
    idle_days: int
    yield_bps: int
    opportunity_bps: int


@strawberry.type
class CorridorEfficiencyType:
    name: str
    pair: str
    status: str
    cost_bps: int
    benchmark_bps: int
    excess_bps: int
    monthly_overspend: float


@strawberry.type
class TreasuryEfficiencyReportType:
    correlation_id: str
    account_count: int
    corridor_count: int
    all_efficient: bool
    idle_account_count: int
    underyielding_count: int
    inefficient_corridor_count: int
    accounts: List[AccountEfficiencyType]
    corridors: List[CorridorEfficiencyType]


@strawberry.type
class Query:
    @strawberry.field
    async def efficiency_report(self) -> TreasuryEfficiencyReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = EfficiencyEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return TreasuryEfficiencyReportType(
            correlation_id=report.correlation_id,
            account_count=report.account_count,
            corridor_count=report.corridor_count,
            all_efficient=report.all_efficient,
            idle_account_count=report.idle_account_count,
            underyielding_count=report.underyielding_count,
            inefficient_corridor_count=report.inefficient_corridor_count,
            accounts=[
                AccountEfficiencyType(
                    name=a.name,
                    currency=a.currency,
                    status=a.status.value,
                    idle_amount=float(a.idle_amount),
                    idle_days=a.idle_days,
                    yield_bps=a.yield_bps,
                    opportunity_bps=a.opportunity_bps,
                )
                for a in report.accounts
            ],
            corridors=[
                CorridorEfficiencyType(
                    name=c.name,
                    pair=c.pair,
                    status=c.status.value,
                    cost_bps=c.cost_bps,
                    benchmark_bps=c.benchmark_bps,
                    excess_bps=c.excess_bps,
                    monthly_overspend=float(c.monthly_overspend),
                )
                for c in report.corridors
            ],
        )


schema = strawberry.Schema(query=Query)
