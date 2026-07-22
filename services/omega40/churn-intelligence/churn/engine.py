"""Churn & Retention Intelligence engine: scores a snapshot into a
LICK-signed report with PROPOSE-ONLY runbooks. Read-only; posts nothing."""

from __future__ import annotations

from typing import List

from .churn import (
    cohort_drift,
    dormancy_view,
    score_customers,
)
from .config import Settings
from .models import (
    ChurnReport,
    ChurnSnapshot,
    ChurnStatus,
    CohortDrift,
    CustomerChurnRisk,
    DormancySignal,
)
from .runbooks import build_proposals
from .security import LickSigner


class ChurnEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def score(self, snapshot: ChurnSnapshot) -> List[CustomerChurnRisk]:
        return score_customers(snapshot.customers, self._settings)

    def analyze(self, snapshot: ChurnSnapshot, correlation_id: str) -> ChurnReport:
        scored = self.score(snapshot)
        drifts = cohort_drift(snapshot.cohorts, self._settings)
        proposals = build_proposals(scored, drifts, self._settings, correlation_id)

        degraded = sum(1 for s in scored if s.status == ChurnStatus.DEGRADED)
        failing = sum(1 for s in scored if s.status == ChurnStatus.FAILING)
        breaches = sum(
            (1 if s.dormancy_breach else 0)
            + (1 if s.frequency_breach else 0)
            + (1 if s.monetary_breach else 0)
            for s in scored
        )
        all_healthy = all(s.status == ChurnStatus.HEALTHY for s in scored)

        report = ChurnReport(
            correlationId=correlation_id,
            customerCount=len(scored),
            allHealthy=all_healthy,
            degradedCount=degraded,
            failingCount=failing,
            breachCount=breaches,
            customers=scored,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report

    def dormancy(self, snapshot: ChurnSnapshot) -> List[DormancySignal]:
        return dormancy_view(self.score(snapshot))

    def cohorts(self, snapshot: ChurnSnapshot) -> List[CohortDrift]:
        return cohort_drift(snapshot.cohorts, self._settings)
