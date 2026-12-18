"""Optional GraphQL surface (Strawberry). Read-only: exposes the CX journey
report for a supplied snapshot. Amounts are serialized as Float / string per
field."""

from __future__ import annotations

from typing import List, Optional

import strawberry
from strawberry.scalars import JSON

from .config import get_settings
from .engine import CxEngine
from .models import JourneySnapshot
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
class FunnelScoreType:
    funnel_id: str
    segment: str
    channel: str
    cohort: str
    journey_key: str
    status: str
    stage_count: int
    entrants: int
    conversion_rate: float
    min_conversion_rate: float
    conversion_weak: bool
    activation_stage_id: str
    activation_rate: float
    min_activation_rate: float
    activation_breach: bool
    worst_dropoff_stage_id: str
    worst_dropoff_rate: float
    max_dropoff_rate: float
    dropoff_breach: bool
    dropoff_warn: bool
    time_to_value_hours: float
    max_time_to_value_hours: float
    ttv_breach: bool
    friction_density: float
    friction_ceiling: float
    friction_breach: bool
    total_friction_events: int
    score: float
    rationale: str


@strawberry.type
class JourneyReportType:
    correlation_id: str
    generated_at: str
    funnel_count: int
    all_healthy: bool
    degraded_count: int
    failing_count: int
    breach_count: int
    funnels: List[FunnelScoreType]
    proposals: List[RunbookProposalType]


def _build_report(snapshot_json: Optional[JSON]) -> JourneyReportType:
    settings = get_settings()
    engine = CxEngine(settings, LickSigner(settings))
    payload = snapshot_json or {}
    snapshot = JourneySnapshot.model_validate(payload)
    report = engine.analyze(snapshot, new_correlation_id())
    return JourneyReportType(
        correlation_id=report.correlation_id,
        generated_at=report.generated_at.isoformat(),
        funnel_count=report.funnel_count,
        all_healthy=report.all_healthy,
        degraded_count=report.degraded_count,
        failing_count=report.failing_count,
        breach_count=report.breach_count,
        funnels=[
            FunnelScoreType(
                funnel_id=f.funnel_id,
                segment=f.segment,
                channel=f.channel,
                cohort=f.cohort,
                journey_key=f.journey_key,
                status=f.status.value,
                stage_count=f.stage_count,
                entrants=f.entrants,
                conversion_rate=float(f.conversion_rate),
                min_conversion_rate=float(f.min_conversion_rate),
                conversion_weak=f.conversion_weak,
                activation_stage_id=f.activation_stage_id,
                activation_rate=float(f.activation_rate),
                min_activation_rate=float(f.min_activation_rate),
                activation_breach=f.activation_breach,
                worst_dropoff_stage_id=f.worst_dropoff_stage_id,
                worst_dropoff_rate=float(f.worst_dropoff_rate),
                max_dropoff_rate=float(f.max_dropoff_rate),
                dropoff_breach=f.dropoff_breach,
                dropoff_warn=f.dropoff_warn,
                time_to_value_hours=float(f.time_to_value_hours),
                max_time_to_value_hours=float(f.max_time_to_value_hours),
                ttv_breach=f.ttv_breach,
                friction_density=float(f.friction_density),
                friction_ceiling=float(f.friction_ceiling),
                friction_breach=f.friction_breach,
                total_friction_events=f.total_friction_events,
                score=float(f.score),
                rationale=f.rationale,
            )
            for f in report.funnels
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
    def cx_report(self, snapshot: Optional[JSON] = None) -> JourneyReportType:
        return _build_report(snapshot)


schema = strawberry.Schema(query=Query)
