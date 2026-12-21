"""Fraud Pattern Intelligence engine — read-only fraud surveillance.

SHADOW-MODE. Given a fraud snapshot (subjects + their recent payment events), the
engine scores fraud signals per subject, then PROPOSES (never blocks or holds)
step-up-auth / hold-review / device-block-review / investigate runbooks. Every
report is LICK-signed; money uses exact Decimal.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .models import FraudReport, FraudSnapshot, SubjectStatus
from .runbooks import build_proposals
from .security import LickSigner
from .signals import assess_subjects


class FraudEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: FraudSnapshot, correlation_id: str) -> FraudReport:
        subjects = assess_subjects(snapshot.subjects, self._settings)
        proposals = build_proposals(subjects, correlation_id)

        block = sum(1 for s in subjects if s.status == SubjectStatus.BLOCK_REVIEW)
        review = sum(1 for s in subjects if s.status == SubjectStatus.REVIEW)
        clear = all(s.status == SubjectStatus.CLEAR for s in subjects)

        report = FraudReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            subjectCount=len(snapshot.subjects),
            clear=clear,
            blockReviewCount=block,
            reviewCount=review,
            subjects=subjects,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
