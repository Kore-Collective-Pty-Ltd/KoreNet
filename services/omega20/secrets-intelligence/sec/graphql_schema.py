"""Strawberry GraphQL schema for read-only secrets-intelligence analysis."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

import strawberry

from .config import get_settings
from .engine import SecretsEngine
from .models import ItemKind, SecretItem, SecretsSnapshot
from .security import LickSigner, new_correlation_id


@strawberry.input
class SecretItemInput:
    name: str
    kind: str
    source: str
    created_at: datetime
    expires_at: Optional[datetime] = None
    last_rotated_at: Optional[datetime] = None
    rotation_sla_days: Optional[int] = None
    exposure_hits: int = 0
    owner: Optional[str] = None


@strawberry.type
class ItemAssessmentType:
    name: str
    kind: str
    source: str
    state: str
    severity: str
    days_to_expiry: Optional[int]
    days_since_rotation: Optional[int]
    rotation_sla_days: int
    rotation_stale_ratio: Optional[str]
    exposure_hits: int
    reasons: List[str]


@strawberry.type
class RunbookProposalType:
    runbook_id: str
    title: str
    rationale: str
    confirmation_phrase: str


@strawberry.type
class SecretsReportType:
    report_id: str
    correlation_id: str
    generated_at: datetime
    item_count: int
    healthy_count: int
    expiring_count: int
    expired_count: int
    rotation_stale_count: int
    exposed_count: int
    worst_severity: str
    assessments: List[ItemAssessmentType]
    proposals: List[RunbookProposalType]
    lick_key_id: Optional[str]


def _build(items: List[SecretItemInput]) -> SecretsReportType:
    settings = get_settings()
    signer = LickSigner(settings)
    engine = SecretsEngine(settings, signer)
    snapshot = SecretsSnapshot(
        generated_at=datetime.utcnow(),
        items=[
            SecretItem(
                name=i.name,
                kind=ItemKind(i.kind),
                source=i.source,
                created_at=i.created_at,
                expires_at=i.expires_at,
                last_rotated_at=i.last_rotated_at,
                rotation_sla_days=i.rotation_sla_days,
                exposure_hits=i.exposure_hits,
                owner=i.owner,
            )
            for i in items
        ],
    )
    report = engine.build_report(snapshot, new_correlation_id())
    return SecretsReportType(
        report_id=report.report_id,
        correlation_id=report.correlation_id,
        generated_at=report.generated_at,
        item_count=report.item_count,
        healthy_count=report.healthy_count,
        expiring_count=report.expiring_count,
        expired_count=report.expired_count,
        rotation_stale_count=report.rotation_stale_count,
        exposed_count=report.exposed_count,
        worst_severity=report.worst_severity.value,
        assessments=[
            ItemAssessmentType(
                name=a.name,
                kind=a.kind.value,
                source=a.source,
                state=a.state.value,
                severity=a.severity.value,
                days_to_expiry=a.days_to_expiry,
                days_since_rotation=a.days_since_rotation,
                rotation_sla_days=a.rotation_sla_days,
                rotation_stale_ratio=(
                    str(a.rotation_stale_ratio)
                    if a.rotation_stale_ratio is not None
                    else None
                ),
                exposure_hits=a.exposure_hits,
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
    @strawberry.field(description="Analyze a set of secret/certificate items.")
    def analyze(self, items: List[SecretItemInput]) -> SecretsReportType:
        return _build(items)


schema = strawberry.Schema(query=Query)
