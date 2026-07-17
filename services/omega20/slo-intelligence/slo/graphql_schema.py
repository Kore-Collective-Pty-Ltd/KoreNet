"""Strawberry GraphQL schema for SLO Intelligence (lazy-imported by app.py)."""

from __future__ import annotations

from typing import List

import strawberry

from .config import get_settings
from .engine import SloEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class ErrorBudgetType:
    slo_name: str
    sli: str
    objective: float
    budget_consumed_fraction: float
    budget_remaining_fraction: float
    compliant: bool
    exhausted: bool


@strawberry.type
class BurnRateType:
    slo_name: str
    window: str
    burn_rate: float
    severity: str
    threshold_exceeded: bool


@strawberry.type
class SloReportType:
    correlation_id: str
    slo_count: int
    overall_compliant: bool
    error_budgets: List[ErrorBudgetType]
    burn_rates: List[BurnRateType]


@strawberry.type
class Query:
    @strawberry.field
    async def slo_report(self) -> SloReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = SloEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return SloReportType(
            correlation_id=report.correlation_id,
            slo_count=report.slo_count,
            overall_compliant=report.overall_compliant,
            error_budgets=[
                ErrorBudgetType(
                    slo_name=eb.slo_name,
                    sli=eb.sli,
                    objective=float(eb.objective),
                    budget_consumed_fraction=float(eb.budget_consumed_fraction),
                    budget_remaining_fraction=float(eb.budget_remaining_fraction),
                    compliant=eb.compliant,
                    exhausted=eb.exhausted,
                )
                for eb in report.error_budgets
            ],
            burn_rates=[
                BurnRateType(
                    slo_name=br.slo_name,
                    window=br.window,
                    burn_rate=float(br.burn_rate),
                    severity=br.severity.value,
                    threshold_exceeded=br.threshold_exceeded,
                )
                for br in report.burn_rates
            ],
        )


schema = strawberry.Schema(query=Query)
