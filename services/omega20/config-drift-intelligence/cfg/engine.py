"""Report engine — orchestrates assessment, proposals, and LICK signing."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List

from . import drift, runbooks
from .config import Settings
from .models import (
    DriftReport,
    DriftSnapshot,
    DriftState,
    ResourceAssessment,
    Severity,
)
from .security import LickSigner

_SEVERITY_ORDER = {Severity.OK: 0, Severity.WARNING: 1, Severity.CRITICAL: 2}


def _worst(assessments: List[ResourceAssessment]) -> Severity:
    worst = Severity.OK
    for a in assessments:
        if _SEVERITY_ORDER[a.severity] > _SEVERITY_ORDER[worst]:
            worst = a.severity
    return worst


class DriftEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def build_report(self, snapshot: DriftSnapshot, correlation_id: str) -> DriftReport:
        now = datetime.now(timezone.utc)
        assessments = drift.assess_resources(snapshot.resources, self._settings)

        healthy = sum(1 for a in assessments if a.state == DriftState.OK)
        reconcile_stale = sum(
            1 for a in assessments if a.state == DriftState.RECONCILE_STALE
        )
        drifted = sum(1 for a in assessments if a.state == DriftState.DRIFTED)
        unmanaged = sum(1 for a in assessments if a.state == DriftState.UNMANAGED)

        proposals = runbooks.propose(assessments)

        report = DriftReport(
            report_id=str(uuid.uuid4()),
            correlation_id=correlation_id,
            generated_at=now,
            resource_count=len(assessments),
            healthy_count=healthy,
            reconcile_stale_count=reconcile_stale,
            drifted_count=drifted,
            unmanaged_count=unmanaged,
            worst_severity=_worst(assessments),
            assessments=assessments,
            proposals=proposals,
            lick_signature=None,
        )

        signable = report.model_dump(mode="json", exclude={"lick_signature"})
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
