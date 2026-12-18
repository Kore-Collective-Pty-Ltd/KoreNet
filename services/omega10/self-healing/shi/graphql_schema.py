"""GraphQL schema (Strawberry) exposing the self-healing surface read-only.

Queries for the full health report, per-service health, root causes, and
remediation proposals. No mutations — SHI is read/propose-only.
"""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .models import HealthReport
from .security import new_correlation_id


@strawberry.type
class HealthReasonType:
    factor: str
    impact: float
    detail: str


@strawberry.type
class ServiceHealthType:
    name: str
    namespace: str
    score: float
    state: str
    requires_attention: bool
    crash_looping: bool
    rollout_status: str
    reasons: List[HealthReasonType]


@strawberry.type
class AnomalyType:
    metric: str
    service: str
    value: float
    baseline: float
    z_score: float
    direction: str


@strawberry.type
class RootCauseType:
    finding_id: str
    category: str
    summary: str
    affected_services: List[str]
    confidence: float
    evidence: List[str]


@strawberry.type
class RemediationType:
    runbook_id: str
    target: str
    rationale: str
    expected_outcome: str
    risk_tier: str
    confirmation_phrase: str
    addresses_finding: Optional[str]


@strawberry.type
class HealthReportType:
    correlation_id: str
    overall_score: float
    overall_state: str
    services: List[ServiceHealthType]
    anomalies: List[AnomalyType]
    root_causes: List[RootCauseType]
    remediations: List[RemediationType]


def _to_gql(report: HealthReport) -> HealthReportType:
    return HealthReportType(
        correlation_id=report.correlation_id,
        overall_score=report.overall_score,
        overall_state=report.overall_state.value,
        services=[
            ServiceHealthType(
                name=s.name,
                namespace=s.namespace,
                score=s.score,
                state=s.state.value,
                requires_attention=s.requires_attention,
                crash_looping=s.crash_looping,
                rollout_status=s.rollout_status.value,
                reasons=[
                    HealthReasonType(factor=r.factor, impact=r.impact, detail=r.detail)
                    for r in s.reasons
                ],
            )
            for s in report.services
        ],
        anomalies=[
            AnomalyType(
                metric=a.metric,
                service=a.service,
                value=a.value,
                baseline=a.baseline,
                z_score=a.z_score,
                direction=a.direction.value,
            )
            for a in report.anomalies
        ],
        root_causes=[
            RootCauseType(
                finding_id=f.finding_id,
                category=f.category.value,
                summary=f.summary,
                affected_services=f.affected_services,
                confidence=f.confidence,
                evidence=f.evidence,
            )
            for f in report.root_causes
        ],
        remediations=[
            RemediationType(
                runbook_id=r.runbook_id,
                target=r.target,
                rationale=r.rationale,
                expected_outcome=r.expected_outcome,
                risk_tier=r.risk_tier.value,
                confirmation_phrase=r.confirmation_phrase,
                addresses_finding=r.addresses_finding,
            )
            for r in report.remediations
        ],
    )


@strawberry.type
class Query:
    @strawberry.field(description="Full platform self-healing health report.")
    async def health_report(self, info: strawberry.Info) -> HealthReportType:
        engine = info.context["engine"]
        report = await engine.analyze_now(new_correlation_id(), persist=False)
        return _to_gql(report)

    @strawberry.field(description="Historical health snapshots for one service.")
    async def service_history(
        self, info: strawberry.Info, service: str, limit: int = 50
    ) -> List[strawberry.scalars.JSON]:
        repo = info.context["repository"]
        return await repo.service_history(service, limit)


schema = strawberry.Schema(query=Query)
