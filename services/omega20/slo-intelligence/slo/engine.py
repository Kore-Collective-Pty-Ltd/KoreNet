"""SLO Intelligence engine — orchestrates the read-only error-budget pipeline.

Given an SLO snapshot (definitions + observed events), the engine computes
error-budget status, multi-window burn rates, and exhaustion forecasts, then
PROPOSES (never executes) freeze/alert/review runbooks. Every authoritative
report is LICK-signed. Ratios use exact Decimal arithmetic.
"""

from __future__ import annotations

from datetime import datetime

from .burnrate import compute_burn_rates, forecast_budgets
from .config import Settings
from .errorbudget import compute_error_budgets
from .models import SloReport, SloSnapshot
from .runbooks import build_proposals
from .security import LickSigner


class SloEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: SloSnapshot, correlation_id: str) -> SloReport:
        error_budgets = compute_error_budgets(snapshot.slos, self._settings)
        burn_rates = compute_burn_rates(snapshot.slos, self._settings)
        forecasts = forecast_budgets(snapshot.slos, self._settings)

        proposals = build_proposals(
            error_budgets, burn_rates, forecasts, self._settings, correlation_id
        )

        overall_compliant = all(eb.compliant for eb in error_budgets)

        report = SloReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            sloCount=len(snapshot.slos),
            overallCompliant=overall_compliant,
            errorBudgets=error_budgets,
            burnRates=burn_rates,
            forecasts=forecasts,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
