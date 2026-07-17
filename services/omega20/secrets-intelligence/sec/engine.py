"""Report engine — orchestrates assessment, proposals, and LICK signing."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List

from . import lifecycle, runbooks
from .config import Settings
from .models import (
    ItemAssessment,
    LifecycleState,
    SecretsReport,
    SecretsSnapshot,
    Severity,
)
from .security import LickSigner

_SEVERITY_ORDER = {Severity.OK: 0, Severity.WARNING: 1, Severity.CRITICAL: 2}


def _worst(assessments: List[ItemAssessment]) -> Severity:
    worst = Severity.OK
    for a in assessments:
        if _SEVERITY_ORDER[a.severity] > _SEVERITY_ORDER[worst]:
            worst = a.severity
    return worst


class SecretsEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def build_report(
        self, snapshot: SecretsSnapshot, correlation_id: str
    ) -> SecretsReport:
        now = datetime.now(timezone.utc)
        assessments = lifecycle.assess_items(snapshot.items, now, self._settings)

        healthy = sum(1 for a in assessments if a.state == LifecycleState.OK)
        expiring = sum(1 for a in assessments if a.state == LifecycleState.EXPIRING)
        expired = sum(1 for a in assessments if a.state == LifecycleState.EXPIRED)
        stale = sum(1 for a in assessments if a.state == LifecycleState.ROTATION_STALE)
        exposed = sum(1 for a in assessments if a.state == LifecycleState.EXPOSED)

        proposals = runbooks.propose(assessments)

        report = SecretsReport(
            report_id=str(uuid.uuid4()),
            correlation_id=correlation_id,
            generated_at=now,
            item_count=len(assessments),
            healthy_count=healthy,
            expiring_count=expiring,
            expired_count=expired,
            rotation_stale_count=stale,
            exposed_count=exposed,
            worst_severity=_worst(assessments),
            assessments=assessments,
            proposals=proposals,
            lick_signature=None,
        )

        signable = report.model_dump(mode="json", exclude={"lick_signature"})
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
