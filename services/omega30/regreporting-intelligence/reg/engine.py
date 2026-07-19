"""Regulatory Reporting Intelligence engine — read-only surveillance.

SHADOW-MODE. Given a reporting snapshot (obligations + their filing windows),
the engine scores report-completeness and timeliness findings per obligation,
then PROPOSES (never submits or files) filing-draft / completeness-review /
late-submission / coverage-gap runbooks. Every authoritative report is
LICK-signed; reported monetary values use exact Decimal.
"""

from __future__ import annotations

from datetime import datetime

from .completeness import assess_obligations
from .config import Settings
from .models import ObligationStatus, RegReport, ReportingSnapshot
from .runbooks import build_proposals
from .security import LickSigner


class RegEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: ReportingSnapshot, correlation_id: str) -> RegReport:
        obligations = assess_obligations(snapshot.obligations, self._settings)
        proposals = build_proposals(obligations, correlation_id)

        alert = sum(1 for o in obligations if o.status == ObligationStatus.ALERT)
        monitor = sum(1 for o in obligations if o.status == ObligationStatus.MONITOR)
        clear = all(o.status == ObligationStatus.CLEAR for o in obligations)

        report = RegReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            obligationCount=len(snapshot.obligations),
            clear=clear,
            alertCount=alert,
            monitorCount=monitor,
            obligations=obligations,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
