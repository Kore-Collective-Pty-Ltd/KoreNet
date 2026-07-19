"""Report engine — orchestrates assessment, proposals, and LICK signing."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from . import lifecycle, runbooks
from .config import Settings
from .models import (
    CaseAssessment,
    CaseStatus,
    KycReport,
    KycSnapshot,
    Severity,
)
from .security import LickSigner

_SEVERITY_ORDER = {Severity.OK: 0, Severity.WARNING: 1, Severity.CRITICAL: 2}


def _worst(assessments: List[CaseAssessment]) -> Severity:
    worst = Severity.OK
    for a in assessments:
        if _SEVERITY_ORDER[a.severity] > _SEVERITY_ORDER[worst]:
            worst = a.severity
    return worst


class KycEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def build_report(self, snapshot: KycSnapshot, correlation_id: str) -> KycReport:
        now = datetime.now(timezone.utc)
        assessments = lifecycle.assess_cases(snapshot.cases, self._settings)

        def _count(status: CaseStatus) -> int:
            return sum(1 for a in assessments if a.status == status)

        proposals = runbooks.propose(assessments, correlation_id)

        report = KycReport(
            correlationId=correlation_id,
            generatedAt=now,
            caseCount=len(assessments),
            clear=all(a.status == CaseStatus.OK for a in assessments),
            reviewDueCount=_count(CaseStatus.REVIEW_DUE),
            reviewOverdueCount=_count(CaseStatus.REVIEW_OVERDUE),
            docExpiringCount=_count(CaseStatus.DOC_EXPIRING),
            docExpiredCount=_count(CaseStatus.DOC_EXPIRED),
            eddRequiredCount=_count(CaseStatus.EDD_REQUIRED),
            worstSeverity=_worst(assessments),
            cases=assessments,
            proposals=proposals,
            lickSignature=None,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
