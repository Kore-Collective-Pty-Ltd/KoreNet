"""AML / Transaction Monitoring Intelligence engine — read-only surveillance.

SHADOW-MODE. Given a monitoring snapshot (subjects + their transaction windows),
the engine scores laundering typologies per subject, then PROPOSES (never files
or freezes) SAR / enhanced-monitoring / freeze-review / network-investigation
runbooks. Every authoritative report is LICK-signed; money uses exact Decimal.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .models import AmlReport, MonitoringSnapshot, SubjectStatus
from .runbooks import build_proposals
from .security import LickSigner
from .typologies import assess_subjects


class AmlEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: MonitoringSnapshot, correlation_id: str) -> AmlReport:
        subjects = assess_subjects(snapshot.subjects, self._settings)
        proposals = build_proposals(subjects, correlation_id)

        alert = sum(1 for s in subjects if s.status == SubjectStatus.ALERT)
        monitor = sum(1 for s in subjects if s.status == SubjectStatus.MONITOR)
        clear = all(s.status == SubjectStatus.CLEAR for s in subjects)

        report = AmlReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            subjectCount=len(snapshot.subjects),
            clear=clear,
            alertCount=alert,
            monitorCount=monitor,
            subjects=subjects,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
