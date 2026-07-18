"""Carbon Intelligence engine — the read-only sustainability pipeline.

Given a carbon snapshot (workloads + regions), the engine computes per-workload
energy + kgCO2e footprints and carbon-aware region recommendations, then
PROPOSES (never executes) reschedule/rightsize/review runbooks. Every
authoritative report is LICK-signed. Emissions use exact Decimal arithmetic.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from .carbon import compute_footprints, recommend_regions, totals
from .config import Settings
from .models import CarbonReport, CarbonSnapshot
from .runbooks import build_proposals
from .security import LickSigner

_R6 = Decimal("0.000001")


class CarbonEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(self, snapshot: CarbonSnapshot, correlation_id: str) -> CarbonReport:
        footprints = compute_footprints(snapshot, self._settings)
        recommendations = recommend_regions(snapshot, self._settings)
        total_kg, total_kwh = totals(footprints)

        proposals = build_proposals(
            footprints, recommendations, total_kg, self._settings, correlation_id
        )

        potential = sum(
            (r.saving_kg_co2e for r in recommendations), Decimal("0")
        ).quantize(_R6)

        report = CarbonReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            workloadCount=len(snapshot.workloads),
            totalKgCo2e=total_kg,
            totalEnergyKwh=total_kwh,
            potentialSavingKgCo2e=potential,
            footprints=footprints,
            recommendations=recommendations,
            proposals=proposals,
        )

        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
