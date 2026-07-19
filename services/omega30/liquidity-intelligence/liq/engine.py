"""Report engine — orchestrates assessment, proposals, and LICK signing."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from . import liquidity, runbooks
from .config import Settings
from .models import (
    LiquidityReport,
    LiquiditySnapshot,
    PositionAssessment,
    PositionStatus,
    Severity,
)
from .security import LickSigner

_SEVERITY_ORDER = {Severity.OK: 0, Severity.WARNING: 1, Severity.CRITICAL: 2}


def _worst(assessments: List[PositionAssessment]) -> Severity:
    worst = Severity.OK
    for a in assessments:
        if _SEVERITY_ORDER[a.severity] > _SEVERITY_ORDER[worst]:
            worst = a.severity
    return worst


class LiquidityEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def build_report(
        self, snapshot: LiquiditySnapshot, correlation_id: str
    ) -> LiquidityReport:
        now = datetime.now(timezone.utc)
        assessments = liquidity.assess_positions(snapshot.positions, self._settings)

        breach = sum(1 for a in assessments if a.status == PositionStatus.BREACH)
        at_risk = sum(1 for a in assessments if a.status == PositionStatus.AT_RISK)
        proposals = runbooks.propose(assessments, correlation_id)

        report = LiquidityReport(
            correlationId=correlation_id,
            generatedAt=now,
            positionCount=len(assessments),
            clear=all(a.status == PositionStatus.OK for a in assessments),
            breachCount=breach,
            atRiskCount=at_risk,
            worstSeverity=_worst(assessments),
            positions=assessments,
            proposals=proposals,
            lickSignature=None,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
