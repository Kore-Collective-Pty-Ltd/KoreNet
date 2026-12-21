"""Strawberry GraphQL schema for read-only config-drift analysis."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

import strawberry
from strawberry.scalars import JSON

from .config import get_settings
from .engine import DriftEngine
from .models import ConfigResource, DriftSnapshot, ResourceKind
from .security import LickSigner, new_correlation_id


@strawberry.input
class ConfigResourceInput:
    name: str
    kind: str
    namespace: str = "default"
    managed_by: str = "manual"
    desired: Optional[JSON] = None
    actual: Optional[JSON] = None
    last_reconciled_days_ago: Optional[int] = None
    reconcile_sla_days: Optional[int] = None


@strawberry.type
class FieldDriftType:
    field: str
    change_type: str
    desired: Optional[str]
    actual: Optional[str]
    sensitive: bool


@strawberry.type
class ResourceAssessmentType:
    name: str
    kind: str
    namespace: str
    managed_by: str
    state: str
    severity: str
    drifted_field_count: int
    total_field_count: int
    drift_fraction: str
    sensitive_drift: bool
    days_since_reconcile: Optional[int]
    reconcile_sla_days: int
    reconcile_stale_ratio: Optional[str]
    drifts: List[FieldDriftType]
    reasons: List[str]


@strawberry.type
class RunbookProposalType:
    runbook_id: str
    title: str
    rationale: str
    confirmation_phrase: str


@strawberry.type
class DriftReportType:
    report_id: str
    correlation_id: str
    generated_at: datetime
    resource_count: int
    healthy_count: int
    reconcile_stale_count: int
    drifted_count: int
    unmanaged_count: int
    worst_severity: str
    assessments: List[ResourceAssessmentType]
    proposals: List[RunbookProposalType]
    lick_key_id: Optional[str]


def _as_str_map(value: Optional[JSON]) -> dict:
    if not value:
        return {}
    return {str(k): str(v) for k, v in dict(value).items()}


def _build(resources: List[ConfigResourceInput]) -> DriftReportType:
    settings = get_settings()
    signer = LickSigner(settings)
    engine = DriftEngine(settings, signer)
    snapshot = DriftSnapshot(
        generated_at=datetime.now(timezone.utc),
        resources=[
            ConfigResource(
                name=r.name,
                kind=ResourceKind(r.kind),
                namespace=r.namespace,
                managed_by=r.managed_by,
                desired=_as_str_map(r.desired),
                actual=_as_str_map(r.actual),
                last_reconciled_days_ago=r.last_reconciled_days_ago,
                reconcile_sla_days=r.reconcile_sla_days,
            )
            for r in resources
        ],
    )
    report = engine.build_report(snapshot, new_correlation_id())
    return DriftReportType(
        report_id=report.report_id,
        correlation_id=report.correlation_id,
        generated_at=report.generated_at,
        resource_count=report.resource_count,
        healthy_count=report.healthy_count,
        reconcile_stale_count=report.reconcile_stale_count,
        drifted_count=report.drifted_count,
        unmanaged_count=report.unmanaged_count,
        worst_severity=report.worst_severity.value,
        assessments=[
            ResourceAssessmentType(
                name=a.name,
                kind=a.kind.value,
                namespace=a.namespace,
                managed_by=a.managed_by,
                state=a.state.value,
                severity=a.severity.value,
                drifted_field_count=a.drifted_field_count,
                total_field_count=a.total_field_count,
                drift_fraction=str(a.drift_fraction),
                sensitive_drift=a.sensitive_drift,
                days_since_reconcile=a.days_since_reconcile,
                reconcile_sla_days=a.reconcile_sla_days,
                reconcile_stale_ratio=(
                    str(a.reconcile_stale_ratio)
                    if a.reconcile_stale_ratio is not None
                    else None
                ),
                drifts=[
                    FieldDriftType(
                        field=d.field,
                        change_type=d.change_type.value,
                        desired=d.desired,
                        actual=d.actual,
                        sensitive=d.sensitive,
                    )
                    for d in a.drifts
                ],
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
    @strawberry.field(description="Analyze desired-vs-actual config resources.")
    def analyze(self, resources: List[ConfigResourceInput]) -> DriftReportType:
        return _build(resources)


schema = strawberry.Schema(query=Query)
