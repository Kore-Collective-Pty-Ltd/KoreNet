"""Report engine — orchestrates assessment, proposals, and LICK signing."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import List

from . import blastradius, runbooks
from .config import Settings
from .models import (
    NodeAssessment,
    ResilienceReport,
    ResilienceSnapshot,
    ResilienceState,
    Severity,
)
from .security import LickSigner

_SEVERITY_ORDER = {Severity.OK: 0, Severity.WARNING: 1, Severity.CRITICAL: 2}


def _worst(assessments: List[NodeAssessment]) -> Severity:
    worst = Severity.OK
    for a in assessments:
        if _SEVERITY_ORDER[a.severity] > _SEVERITY_ORDER[worst]:
            worst = a.severity
    return worst


class ResilienceEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def build_report(
        self, snapshot: ResilienceSnapshot, correlation_id: str
    ) -> ResilienceReport:
        now = datetime.now(timezone.utc)
        assessments = blastradius.assess_nodes(snapshot.nodes, self._settings)

        healthy = sum(1 for a in assessments if a.state == ResilienceState.OK)
        drill_stale = sum(
            1 for a in assessments if a.state == ResilienceState.DRILL_STALE
        )
        high_blast = sum(
            1 for a in assessments if a.state == ResilienceState.HIGH_BLAST_RADIUS
        )
        spof = sum(1 for a in assessments if a.state == ResilienceState.SPOF)

        proposals = runbooks.propose(assessments)

        report = ResilienceReport(
            report_id=str(uuid.uuid4()),
            correlation_id=correlation_id,
            generated_at=now,
            node_count=len(assessments),
            healthy_count=healthy,
            drill_stale_count=drill_stale,
            high_blast_radius_count=high_blast,
            spof_count=spof,
            worst_severity=_worst(assessments),
            assessments=assessments,
            proposals=proposals,
            lick_signature=None,
        )

        signable = report.model_dump(mode="json", exclude={"lick_signature"})
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
