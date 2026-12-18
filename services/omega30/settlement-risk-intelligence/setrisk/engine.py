"""Settlement & Payment Risk Intelligence engine — read-only risk scoring.

SHADOW-MODE. Given a settlement snapshot (pending obligations / FX legs), the
engine scores Herstatt (principal) risk, CLS-eligibility gaps, and failed-trade
forecasts, then PROPOSES (never executes) route-to-CLS / mitigate-Herstatt /
escalate-fail-risk / chase-confirmation runbooks. Every report is LICK-signed;
amounts use exact Decimal.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from .config import Settings
from .models import ObligationStatus, RiskReport, RiskSnapshot
from .risk import score_obligations
from .runbooks import build_proposals
from .security import LickSigner


class RiskEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: RiskSnapshot, correlation_id: str) -> RiskReport:
        obligations = score_obligations(snapshot.obligations, self._settings)
        proposals = build_proposals(obligations, correlation_id)

        herstatt = sum(1 for o in obligations if o.herstatt_risk)
        cls_gaps = sum(1 for o in obligations if o.cls_gap)
        critical = sum(1 for o in obligations if o.status == ObligationStatus.CRITICAL)
        at_risk = sum(1 for o in obligations if o.status == ObligationStatus.AT_RISK)
        all_clear = all(o.status == ObligationStatus.OK for o in obligations)
        total_exposure = sum(
            (Decimal(o.herstatt_exposure) for o in obligations), Decimal("0")
        )

        report = RiskReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            obligationCount=len(snapshot.obligations),
            allClear=all_clear,
            herstattCount=herstatt,
            clsGapCount=cls_gaps,
            atRiskCount=at_risk,
            criticalCount=critical,
            totalHerstattExposure=str(total_exposure),
            obligations=obligations,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
