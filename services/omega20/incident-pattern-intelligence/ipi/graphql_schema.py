"""Optional GraphQL read surface for incident-pattern intelligence.

Exposes read-only ``patternReport`` and ``clusters`` queries over an inline incident
history. Mounted lazily by the app so a missing Strawberry install never blocks the REST
service. The GraphQL surface is read-only and computes clusters, patterns and
propose-only recommendations without executing anything.
"""

from __future__ import annotations

from typing import List, Optional

import strawberry

from .clustering import build_clusters
from .config import get_settings
from .models import Incident, Severity
from .patterns import detect_patterns
from .runbooks import build_proposals
from .security import new_correlation_id


@strawberry.input
class IncidentInput:
    id: str
    service: str
    category: str
    started_at: str
    severity: str = "MEDIUM"
    resolved_at: Optional[str] = None
    runbook_linked: bool = False


@strawberry.type
class IncidentClusterType:
    cluster_key: str
    service: str
    category: str
    occurrence_count: int
    resolved_count: int
    open_count: int
    recurrence_rate: str
    mean_mttr_minutes: str
    median_mttr_minutes: str
    mttr_driver_score: str
    trend: str
    has_runbook: bool
    status: str


@strawberry.type
class IncidentPatternType:
    target: str
    pattern_type: str
    severity: str
    detail: str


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
class PatternReportType:
    correlation_id: str
    incident_count: int
    cluster_count: int
    chronic_count: int
    failing_count: int
    all_clusters_healthy: bool
    clusters: List[IncidentClusterType]
    patterns: List[IncidentPatternType]
    proposals: List[RunbookProposalType]


def _to_incident(item: IncidentInput) -> Incident:
    return Incident(
        id=item.id,
        service=item.service,
        category=item.category,
        severity=Severity(item.severity),
        startedAt=item.started_at,
        resolvedAt=item.resolved_at,
        runbookLinked=item.runbook_linked,
    )


def _cluster_type(cluster) -> IncidentClusterType:
    return IncidentClusterType(
        cluster_key=cluster.cluster_key,
        service=cluster.service,
        category=cluster.category,
        occurrence_count=cluster.occurrence_count,
        resolved_count=cluster.resolved_count,
        open_count=cluster.open_count,
        recurrence_rate=str(cluster.recurrence_rate),
        mean_mttr_minutes=str(cluster.mean_mttr_minutes),
        median_mttr_minutes=str(cluster.median_mttr_minutes),
        mttr_driver_score=str(cluster.mttr_driver_score),
        trend=cluster.trend.value,
        has_runbook=cluster.has_runbook,
        status=cluster.status.value,
    )


@strawberry.type
class Query:
    @strawberry.field
    def clusters(self, incidents: List[IncidentInput]) -> List[IncidentClusterType]:
        settings = get_settings()
        records = build_clusters([_to_incident(item) for item in incidents], settings)
        return [_cluster_type(cluster) for cluster in records]

    @strawberry.field
    def pattern_report(self, incidents: List[IncidentInput]) -> PatternReportType:
        settings = get_settings()
        parsed = [_to_incident(item) for item in incidents]
        correlation_id = new_correlation_id()

        clusters = build_clusters(parsed, settings)
        patterns = detect_patterns(clusters, parsed, settings)
        proposals = build_proposals(patterns, settings, correlation_id)

        chronic_count = sum(
            1
            for cluster in clusters
            if cluster.occurrence_count >= settings.chronic_threshold
        )
        failing_count = sum(
            1 for cluster in clusters if cluster.status.value == "FAILING"
        )
        all_healthy = bool(clusters) and all(
            cluster.status.value == "HEALTHY" for cluster in clusters
        )

        return PatternReportType(
            correlation_id=correlation_id,
            incident_count=len(parsed),
            cluster_count=len(clusters),
            chronic_count=chronic_count,
            failing_count=failing_count,
            all_clusters_healthy=all_healthy,
            clusters=[_cluster_type(cluster) for cluster in clusters],
            patterns=[
                IncidentPatternType(
                    target=pattern.target,
                    pattern_type=pattern.pattern_type.value,
                    severity=pattern.severity.value,
                    detail=pattern.detail,
                )
                for pattern in patterns
            ],
            proposals=[
                RunbookProposalType(
                    runbook_id=proposal.runbook_id,
                    target=proposal.target,
                    rationale=proposal.rationale,
                    expected_outcome=proposal.expected_outcome,
                    confirmation_phrase=proposal.confirmation_phrase,
                    execution_tool=proposal.execution_tool,
                    correlation_id=proposal.correlation_id,
                )
                for proposal in proposals
            ],
        )


schema = strawberry.Schema(query=Query)
