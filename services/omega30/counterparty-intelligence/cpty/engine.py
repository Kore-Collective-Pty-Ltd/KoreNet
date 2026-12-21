"""Counterparty & Credit Risk Intelligence engine — read-only surveillance.

SHADOW-MODE. Given an exposure snapshot (counterparties with exposure, limit,
rating), the engine scores per-counterparty credit-risk signals and portfolio
concentration, then PROPOSES (never executes) reduce-exposure / review-limit /
review-downgrade / diversify runbooks. Every authoritative report is LICK-signed;
money uses exact Decimal.
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .exposure import assess_portfolio
from .models import CounterpartyReport, CounterpartyStatus, ExposureSnapshot
from .runbooks import build_proposals
from .security import LickSigner


class CounterpartyEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self, snapshot: ExposureSnapshot, correlation_id: str
    ) -> CounterpartyReport:
        risks, concentration = assess_portfolio(snapshot.counterparties, self._settings)
        proposals = build_proposals(
            risks, concentration, self._settings, correlation_id
        )

        alert = sum(1 for r in risks if r.status == CounterpartyStatus.ALERT)
        monitor = sum(1 for r in risks if r.status == CounterpartyStatus.MONITOR)
        no_concentration_breach = not (
            concentration.hhi_breach
            or concentration.single_name_breach
            or concentration.top_n_breach
        )

        report = CounterpartyReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            counterpartyCount=len(snapshot.counterparties),
            clear=(alert == 0 and monitor == 0 and no_concentration_breach),
            alertCount=alert,
            monitorCount=monitor,
            totalExposure=concentration.total_exposure,
            concentration=concentration,
            counterparties=risks,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
