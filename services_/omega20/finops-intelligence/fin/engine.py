"""FinOps Intelligence engine — orchestrates the read-only cost pipeline.

Given a cost/usage snapshot, the engine computes rightsizing recommendations,
idle-resource waste, cost anomalies, budget forecasts, and commitment-coverage
gaps, then PROPOSES (never executes) rightsize/deallocate/budget/commitment
runbooks. Every authoritative report is LICK-signed. Money is Decimal.
"""

from __future__ import annotations

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import List

from .config import Settings
from .costs import analyze_commitments, detect_anomalies, forecast_budgets
from .models import FinOpsReport, FinOpsSnapshot
from .rightsizing import analyze_rightsizing
from .runbooks import build_proposals
from .security import LickSigner

_CENTS = Decimal("0.01")


def _money(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


class FinOpsEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: FinOpsSnapshot, correlation_id: str) -> FinOpsReport:
        rightsizing, idle = analyze_rightsizing(snapshot.resources, self._settings)
        anomalies = detect_anomalies(snapshot.costs, self._settings)
        budgets = forecast_budgets(snapshot.budgets)
        commitment_gaps = analyze_commitments(snapshot.commitments, self._settings)

        proposals = build_proposals(
            rightsizing, idle, budgets, commitment_gaps, correlation_id
        )

        total_cost = _money(
            sum((r.monthly_cost for r in snapshot.resources), Decimal("0"))
        )
        potential = _money(
            sum((r.est_monthly_saving for r in rightsizing), Decimal("0"))
        )

        report = FinOpsReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            reportingCurrency=self._settings.reporting_currency,
            totalMonthlyCost=total_cost,
            potentialMonthlySavings=potential,
            rightsizing=rightsizing,
            idleResources=idle,
            anomalies=anomalies,
            budgets=budgets,
            commitmentGaps=commitment_gaps,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
