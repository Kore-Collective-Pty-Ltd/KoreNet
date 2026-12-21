"""PROPOSE-ONLY runbook recommendations.

This service NEVER executes state-changing operations. It proposes runbooks and
returns the exact confirmation phrase a human operator must supply to the
governed runbook-executor. Re-KYC scheduling, document requests, and EDD
initiation happen only through that executor after the confirmation phrase +
PNR preflight pass.
"""

from __future__ import annotations

from typing import List

from .models import CaseAssessment, CaseStatus, RunbookProposal

RB_SCHEDULE_REVIEW = "RB-KYC-SCHEDULE-REVIEW-001"
RB_REQUEST_DOCUMENT = "RB-KYC-REQUEST-DOCUMENT-001"
RB_INITIATE_EDD = "RB-KYC-INITIATE-EDD-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def propose(
    assessments: List[CaseAssessment], correlation_id: str
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    for a in assessments:
        if a.status == CaseStatus.EDD_REQUIRED:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_INITIATE_EDD,
                    target=a.customer,
                    rationale=(
                        f"customer {a.customer} has EDD triggers "
                        f"({', '.join(sorted(a.edd_triggers))}) with EDD not completed."
                    ),
                    expectedOutcome="Enhanced due diligence case opened for analyst review.",
                    confirmationPhrase=_phrase(RB_INITIATE_EDD),
                    correlationId=correlation_id,
                )
            )
        elif a.status in {CaseStatus.DOC_EXPIRED, CaseStatus.DOC_EXPIRING}:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_REQUEST_DOCUMENT,
                    target=a.customer,
                    rationale=(
                        f"customer {a.customer} identity document "
                        f"{'expired' if a.status == CaseStatus.DOC_EXPIRED else 'expiring'} "
                        f"(min_doc_days_to_expiry={a.min_doc_days_to_expiry})."
                    ),
                    expectedOutcome="Refreshed identity document requested from the customer.",
                    confirmationPhrase=_phrase(RB_REQUEST_DOCUMENT),
                    correlationId=correlation_id,
                )
            )
        elif a.status in {CaseStatus.REVIEW_OVERDUE, CaseStatus.REVIEW_DUE}:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_SCHEDULE_REVIEW,
                    target=a.customer,
                    rationale=(
                        f"customer {a.customer} re-KYC is "
                        f"{'overdue' if a.status == CaseStatus.REVIEW_OVERDUE else 'due'} "
                        f"(days_to_review={a.days_to_review}, cycle={a.review_cycle_days}d, "
                        f"risk={a.risk_rating.value})."
                    ),
                    expectedOutcome="Re-KYC / periodic review scheduled for the customer.",
                    confirmationPhrase=_phrase(RB_SCHEDULE_REVIEW),
                    correlationId=correlation_id,
                )
            )
    return proposals
