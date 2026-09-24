"""Strawberry GraphQL schema for read-only KYC/CDD analysis."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional

import strawberry

from .config import get_settings
from .engine import KycEngine
from .models import KycCase, KycDocument, KycSnapshot, RiskRating
from .security import LickSigner, new_correlation_id


@strawberry.input
class KycDocumentInput:
    doc_type: str
    expires_in_days: Optional[int] = None


@strawberry.input
class KycCaseInput:
    customer: str
    risk_rating: str = "MEDIUM"
    prior_risk_rating: Optional[str] = None
    last_reviewed_days_ago: Optional[int] = None
    documents: Optional[List[KycDocumentInput]] = None
    edd_triggers: Optional[List[str]] = None
    edd_completed: bool = False


@strawberry.type
class CaseAssessmentType:
    customer: str
    status: str
    severity: str
    risk_rating: str
    risk_elevated: bool
    review_cycle_days: int
    days_to_review: Optional[int]
    review_progress: Optional[str]
    min_doc_days_to_expiry: Optional[int]
    edd_triggers: List[str]
    reasons: List[str]


@strawberry.type
class RunbookProposalType:
    runbook_id: str
    target: str
    rationale: str
    confirmation_phrase: str


@strawberry.type
class KycReportType:
    correlation_id: str
    generated_at: datetime
    case_count: int
    clear: bool
    review_due_count: int
    review_overdue_count: int
    doc_expiring_count: int
    doc_expired_count: int
    edd_required_count: int
    worst_severity: str
    cases: List[CaseAssessmentType]
    proposals: List[RunbookProposalType]
    lick_key_id: Optional[str]


def _build(cases: List[KycCaseInput]) -> KycReportType:
    settings = get_settings()
    signer = LickSigner(settings)
    engine = KycEngine(settings, signer)
    snapshot = KycSnapshot(
        capturedAt=datetime.now(timezone.utc),
        cases=[
            KycCase(
                customer=c.customer,
                riskRating=RiskRating(c.risk_rating),
                priorRiskRating=(
                    RiskRating(c.prior_risk_rating) if c.prior_risk_rating else None
                ),
                lastReviewedDaysAgo=c.last_reviewed_days_ago,
                documents=[
                    KycDocument(docType=d.doc_type, expiresInDays=d.expires_in_days)
                    for d in (c.documents or [])
                ],
                eddTriggers=list(c.edd_triggers or []),
                eddCompleted=c.edd_completed,
            )
            for c in cases
        ],
    )
    report = engine.build_report(snapshot, new_correlation_id())
    return KycReportType(
        correlation_id=report.correlation_id,
        generated_at=report.generated_at,
        case_count=report.case_count,
        clear=report.clear,
        review_due_count=report.review_due_count,
        review_overdue_count=report.review_overdue_count,
        doc_expiring_count=report.doc_expiring_count,
        doc_expired_count=report.doc_expired_count,
        edd_required_count=report.edd_required_count,
        worst_severity=report.worst_severity.value,
        cases=[
            CaseAssessmentType(
                customer=a.customer,
                status=a.status.value,
                severity=a.severity.value,
                risk_rating=a.risk_rating.value,
                risk_elevated=a.risk_elevated,
                review_cycle_days=a.review_cycle_days,
                days_to_review=a.days_to_review,
                review_progress=(
                    str(a.review_progress) if a.review_progress is not None else None
                ),
                min_doc_days_to_expiry=a.min_doc_days_to_expiry,
                edd_triggers=a.edd_triggers,
                reasons=a.reasons,
            )
            for a in report.cases
        ],
        proposals=[
            RunbookProposalType(
                runbook_id=p.runbook_id,
                target=p.target,
                rationale=p.rationale,
                confirmation_phrase=p.confirmation_phrase,
            )
            for p in report.proposals
        ],
        lick_key_id=(report.lick_signature or {}).get("keyId"),
    )


@strawberry.type
class Query:
    @strawberry.field(description="Analyze a set of KYC/CDD cases.")
    def analyze(self, cases: List[KycCaseInput]) -> KycReportType:
        return _build(cases)


schema = strawberry.Schema(query=Query)
