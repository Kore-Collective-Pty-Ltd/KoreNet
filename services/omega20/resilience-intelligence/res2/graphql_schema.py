"""Strawberry GraphQL schema for read-only resilience analysis."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

import strawberry

from .config import get_settings
from .engine import ResilienceEngine
from .models import ResilienceSnapshot, ServiceNode, ServiceTier
from .security import LickSigner, new_correlation_id


@strawberry.input
class ServiceNodeInput:
    name: str
    tier: str = "STANDARD"
    dependencies: Optional[List[str]] = None
    replicas: int = 1
    has_pdb: bool = False
    last_drill_days_ago: Optional[int] = None
    drill_sla_days: Optional[int] = None
    rto_minutes: Optional[int] = None


@strawberry.type
class NodeAssessmentType:
    name: str
    tier: str
    state: str
    severity: str
    blast_radius: int
    blast_radius_fraction: str
    redundant: bool
    is_spof: bool
    days_since_drill: Optional[int]
    drill_sla_days: int
    drill_stale_ratio: Optional[str]
    dependents: List[str]
    reasons: List[str]


@strawberry.type
class RunbookProposalType:
    runbook_id: str
    title: str
    rationale: str
    confirmation_phrase: str


@strawberry.type
class ResilienceReportType:
    report_id: str
    correlation_id: str
    generated_at: datetime
    node_count: int
    healthy_count: int
    drill_stale_count: int
    high_blast_radius_count: int
    spof_count: int
    worst_severity: str
    assessments: List[NodeAssessmentType]
    proposals: List[RunbookProposalType]
    lick_key_id: Optional[str]


def _build(nodes: List[ServiceNodeInput]) -> ResilienceReportType:
    settings = get_settings()
    signer = LickSigner(settings)
    engine = ResilienceEngine(settings, signer)
    snapshot = ResilienceSnapshot(
        generated_at=datetime.now(timezone.utc),
        nodes=[
            ServiceNode(
                name=n.name,
                tier=ServiceTier(n.tier),
                dependencies=list(n.dependencies or []),
                replicas=n.replicas,
                has_pdb=n.has_pdb,
                last_drill_days_ago=n.last_drill_days_ago,
                drill_sla_days=n.drill_sla_days,
                rto_minutes=n.rto_minutes,
            )
            for n in nodes
        ],
    )
    report = engine.build_report(snapshot, new_correlation_id())
    return ResilienceReportType(
        report_id=report.report_id,
        correlation_id=report.correlation_id,
        generated_at=report.generated_at,
        node_count=report.node_count,
        healthy_count=report.healthy_count,
        drill_stale_count=report.drill_stale_count,
        high_blast_radius_count=report.high_blast_radius_count,
        spof_count=report.spof_count,
        worst_severity=report.worst_severity.value,
        assessments=[
            NodeAssessmentType(
                name=a.name,
                tier=a.tier.value,
                state=a.state.value,
                severity=a.severity.value,
                blast_radius=a.blast_radius,
                blast_radius_fraction=str(a.blast_radius_fraction),
                redundant=a.redundant,
                is_spof=a.is_spof,
                days_since_drill=a.days_since_drill,
                drill_sla_days=a.drill_sla_days,
                drill_stale_ratio=(
                    str(a.drill_stale_ratio)
                    if a.drill_stale_ratio is not None
                    else None
                ),
                dependents=a.dependents,
                reasons=a.reasons,
            )
            for a in report.assessments
        ],
        proposals=[
            RunbookProposalType(
                runbook_id=p.runbook_id,
                title=p.title,
                rationale=p.rationale,
                confirmation_phrase=p.confirmation_phrase,
            )
            for p in report.proposals
        ],
        lick_key_id=(report.lick_signature or {}).get("keyId"),
    )


@strawberry.type
class Query:
    @strawberry.field(description="Analyze a service dependency graph for resilience.")
    def analyze(self, nodes: List[ServiceNodeInput]) -> ResilienceReportType:
        return _build(nodes)


schema = strawberry.Schema(query=Query)
