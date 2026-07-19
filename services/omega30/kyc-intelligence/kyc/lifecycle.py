"""KYC/CDD lifecycle analysis — re-KYC cadence, document expiry, risk drift, EDD.

Pure, deterministic scoring. No I/O, no side effects. Day counts are integers;
the review-cycle progress ratio uses exact :class:`~decimal.Decimal` arithmetic.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import List, Optional

from .config import Settings
from .models import (
    CaseAssessment,
    CaseStatus,
    KycCase,
    RiskRating,
    Severity,
)

_RATIO_Q = Decimal("0.0001")
_RANK = {RiskRating.LOW: 0, RiskRating.MEDIUM: 1, RiskRating.HIGH: 2}


def _min_doc_days(case: KycCase) -> Optional[int]:
    vals = [d.expires_in_days for d in case.documents if d.expires_in_days is not None]
    return min(vals) if vals else None


def assess_case(case: KycCase, settings: Settings) -> CaseAssessment:
    reasons: List[str] = []

    review_cycle = settings.review_cycle_days(case.risk_rating.value)
    last = case.last_reviewed_days_ago
    days_to_review: Optional[int] = None
    review_progress: Optional[Decimal] = None
    if last is not None:
        days_to_review = review_cycle - last
        if review_cycle > 0:
            review_progress = (Decimal(last) / Decimal(review_cycle)).quantize(
                _RATIO_Q, rounding=ROUND_HALF_UP
            )

    min_doc = _min_doc_days(case)

    risk_elevated = (
        case.prior_risk_rating is not None
        and _RANK[case.risk_rating] > _RANK[case.prior_risk_rating]
    )
    if risk_elevated:
        reasons.append(
            f"risk rating rose {case.prior_risk_rating.value}->{case.risk_rating.value}"
        )

    edd_pending = bool(case.edd_triggers) and not case.edd_completed

    review_overdue = days_to_review is not None and days_to_review < 0
    never_reviewed = last is None
    doc_expired = min_doc is not None and min_doc < 0
    doc_expiring = min_doc is not None and 0 <= min_doc <= settings.doc_expiry_warn_days
    review_due = (
        days_to_review is not None and 0 <= days_to_review <= settings.review_warn_days
    )

    # State resolution in strict severity order.
    status = CaseStatus.OK
    severity = Severity.OK

    if edd_pending:
        status = CaseStatus.EDD_REQUIRED
        severity = Severity.CRITICAL
        reasons.append(
            "enhanced due diligence pending: " + ", ".join(sorted(case.edd_triggers))
        )
    elif doc_expired:
        status = CaseStatus.DOC_EXPIRED
        severity = Severity.CRITICAL
        reasons.append(f"identity document expired {abs(min_doc)} day(s) ago")
    elif review_overdue or never_reviewed:
        status = CaseStatus.REVIEW_OVERDUE
        severity = Severity.CRITICAL
        if never_reviewed:
            reasons.append(f"no re-KYC on record (cycle {review_cycle}d)")
        else:
            reasons.append(
                f"re-KYC overdue by {abs(days_to_review)} day(s) "
                f"(cycle {review_cycle}d)"
            )
    elif doc_expiring:
        status = CaseStatus.DOC_EXPIRING
        severity = Severity.WARNING
        reasons.append(f"identity document expires in {min_doc} day(s)")
    elif review_due:
        status = CaseStatus.REVIEW_DUE
        severity = Severity.WARNING
        reasons.append(f"re-KYC due in {days_to_review} day(s) (cycle {review_cycle}d)")
    else:
        reasons.append(
            f"within re-KYC cycle ({review_cycle}d) and document validity; no EDD pending"
        )

    return CaseAssessment(
        customer=case.customer,
        status=status,
        severity=severity,
        risk_rating=case.risk_rating,
        risk_elevated=risk_elevated,
        review_cycle_days=review_cycle,
        days_to_review=days_to_review,
        review_progress=review_progress,
        min_doc_days_to_expiry=min_doc,
        edd_triggers=list(case.edd_triggers),
        reasons=reasons,
    )


def assess_cases(cases: List[KycCase], settings: Settings) -> List[CaseAssessment]:
    return [assess_case(c, settings) for c in cases]
