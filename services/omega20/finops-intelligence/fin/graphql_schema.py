"""Strawberry GraphQL schema for FIN (lazy-imported by app.py)."""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .config import get_settings
from .engine import FinOpsEngine
from .security import LickSigner, new_correlation_id
from .upstream import UpstreamClient


@strawberry.type
class RightsizingType:
    resource_id: str
    current_sku: str
    action: str
    est_monthly_saving: float
    confidence: float
    rationale: str


@strawberry.type
class AnomalyType:
    service: str
    expected: float
    actual: float
    deviation_ratio: float
    severity: str


@strawberry.type
class BudgetType:
    scope: str
    spent: float
    limit: float
    forecast_end_of_month: float
    breach_forecast: bool


@strawberry.type
class FinOpsReportType:
    correlation_id: str
    reporting_currency: str
    total_monthly_cost: float
    potential_monthly_savings: float
    rightsizing: List[RightsizingType]
    anomalies: List[AnomalyType]
    budgets: List[BudgetType]


@strawberry.type
class Query:
    @strawberry.field
    async def finops_report(self) -> FinOpsReportType:
        settings = get_settings()
        signer = LickSigner(settings)
        engine = FinOpsEngine(settings, signer)
        upstream = UpstreamClient(settings)
        correlation_id = new_correlation_id()
        snapshot = await upstream.snapshot(correlation_id)
        report = engine.analyze(snapshot, correlation_id)
        return FinOpsReportType(
            correlation_id=report.correlation_id,
            reporting_currency=report.reporting_currency,
            total_monthly_cost=float(report.total_monthly_cost),
            potential_monthly_savings=float(report.potential_monthly_savings),
            rightsizing=[
                RightsizingType(
                    resource_id=r.resource_id,
                    current_sku=r.current_sku,
                    action=r.action.value,
                    est_monthly_saving=float(r.est_monthly_saving),
                    confidence=r.confidence,
                    rationale=r.rationale,
                )
                for r in report.rightsizing
            ],
            anomalies=[
                AnomalyType(
                    service=a.service,
                    expected=float(a.expected),
                    actual=float(a.actual),
                    deviation_ratio=a.deviation_ratio,
                    severity=a.severity.value,
                )
                for a in report.anomalies
            ],
            budgets=[
                BudgetType(
                    scope=b.scope,
                    spent=float(b.spent),
                    limit=float(b.limit),
                    forecast_end_of_month=float(b.forecast_end_of_month),
                    breach_forecast=b.breach_forecast,
                )
                for b in report.budgets
            ],
        )


schema = strawberry.Schema(query=Query)
