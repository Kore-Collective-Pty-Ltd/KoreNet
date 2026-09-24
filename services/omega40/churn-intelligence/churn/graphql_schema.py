"""Optional GraphQL surface (Strawberry). Read-only: exposes the churn report
for a supplied snapshot. Amounts are serialized as Float / string per field."""

from __future__ import annotations

from typing import List, Optional

import strawberry
from strawberry.scalars import JSON

from .config import get_settings
from .engine import ChurnEngine
from .models import ChurnSnapshot
from .security import LickSigner, new_correlation_id


@strawberry.type
class RunbookProposalType:
    runbook_id: str
    target: str
    rationale: str
    expected_outcome: str
    confirmation_phrase: str
    execution_tool: str
    correlation_id: str


@strawberry.type
class CustomerChurnRiskType:
    customer_id: str
    segment: str
    status: str
    tenure_days: int
    monetary_value: float
    is_vip: bool
    days_since_last_activity: int
    dormancy_threshold_days: int
    dormancy_breach: bool
    dormancy_headroom_days: int
    recency_ratio: float
    prior_frequency: int
    recent_frequency: int
    frequency_decline: float
    frequency_breach: bool
    monetary_decline: float
    monetary_breach: bool
    engagement_score: float
    engagement_low: bool
    churn_risk: float
    score: float
    rationale: str


@strawberry.type
class ChurnReportType:
    correlation_id: str
    generated_at: str
    customer_count: int
    all_healthy: bool
    degraded_count: int
    failing_count: int
    breach_count: int
    customers: List[CustomerChurnRiskType]
    proposals: List[RunbookProposalType]


def _build_report(snapshot_json: Optional[JSON]) -> ChurnReportType:
    settings = get_settings()
    engine = ChurnEngine(settings, LickSigner(settings))
    payload = snapshot_json or {}
    snapshot = ChurnSnapshot.model_validate(payload)
    report = engine.analyze(snapshot, new_correlation_id())
    return ChurnReportType(
        correlation_id=report.correlation_id,
        generated_at=report.generated_at.isoformat(),
        customer_count=report.customer_count,
        all_healthy=report.all_healthy,
        degraded_count=report.degraded_count,
        failing_count=report.failing_count,
        breach_count=report.breach_count,
        customers=[
            CustomerChurnRiskType(
                customer_id=c.customer_id,
                segment=c.segment,
                status=c.status.value,
                tenure_days=c.tenure_days,
                monetary_value=float(c.monetary_value),
                is_vip=c.is_vip,
                days_since_last_activity=c.days_since_last_activity,
                dormancy_threshold_days=c.dormancy_threshold_days,
                dormancy_breach=c.dormancy_breach,
                dormancy_headroom_days=c.dormancy_headroom_days,
                recency_ratio=float(c.recency_ratio),
                prior_frequency=c.prior_frequency,
                recent_frequency=c.recent_frequency,
                frequency_decline=float(c.frequency_decline),
                frequency_breach=c.frequency_breach,
                monetary_decline=float(c.monetary_decline),
                monetary_breach=c.monetary_breach,
                engagement_score=float(c.engagement_score),
                engagement_low=c.engagement_low,
                churn_risk=float(c.churn_risk),
                score=float(c.score),
                rationale=c.rationale,
            )
            for c in report.customers
        ],
        proposals=[
            RunbookProposalType(
                runbook_id=p.runbook_id,
                target=p.target,
                rationale=p.rationale,
                expected_outcome=p.expected_outcome,
                confirmation_phrase=p.confirmation_phrase,
                execution_tool=p.execution_tool,
                correlation_id=p.correlation_id,
            )
            for p in report.proposals
        ],
    )


@strawberry.type
class Query:
    @strawberry.field
    def churn_report(self, snapshot: Optional[JSON] = None) -> ChurnReportType:
        return _build_report(snapshot)


schema = strawberry.Schema(query=Query)
