"""PROPOSE-ONLY runbook builders.

Carbon Intelligence never migrates a workload, resizes a deployment, or changes
a schedule. It PROPOSES gated runbooks:
  * RB-CARBON-RESCHEDULE-REGION-001 — relocate a workload to a greener region.
  * RB-CARBON-RIGHTSIZE-001         — a high-footprint workload should shrink.
  * RB-CARBON-REVIEW-001            — the total footprint warrants a review.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from decimal import Decimal
from typing import List

from .config import Settings
from .models import (
    RegionRecommendation,
    RunbookProposal,
    Severity,
    WorkloadFootprint,
)

RB_RESCHEDULE = "RB-CARBON-RESCHEDULE-REGION-001"
RB_RIGHTSIZE = "RB-CARBON-RIGHTSIZE-001"
RB_REVIEW = "RB-CARBON-REVIEW-001"

_SEVERE = {Severity.HIGH, Severity.CRITICAL}


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    footprints: List[WorkloadFootprint],
    recommendations: List[RegionRecommendation],
    total_kg_co2e: Decimal,
    settings: Settings,
    correlation_id: str,
    max_per_class: int = 50,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    rescheduled: set[str] = set()

    # 1. Carbon-aware region reschedules.
    for rec in recommendations[:max_per_class]:
        key = f"{rec.namespace}/{rec.name}"
        rescheduled.add(key)
        proposals.append(
            RunbookProposal(
                runbookId=RB_RESCHEDULE,
                target=key,
                rationale=rec.rationale,
                expectedOutcome=(
                    f"Relocating '{rec.name}' from '{rec.current_region}' to "
                    f"'{rec.target_region}' (~{rec.saving_kg_co2e} kgCO2e saved) is "
                    "proposed pending human confirmation."
                ),
                confirmationPhrase=_phrase(RB_RESCHEDULE),
                correlationId=correlation_id,
            )
        )

    # 2. High-footprint workloads without a reschedule -> rightsize.
    for f in footprints[:max_per_class]:
        key = f"{f.namespace}/{f.name}"
        if f.severity in _SEVERE and key not in rescheduled:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_RIGHTSIZE,
                    target=key,
                    rationale=(
                        f"Workload '{f.name}' emits {f.kg_co2e} kgCO2e "
                        f"({f.severity.value}); reducing its compute footprint "
                        "would cut emissions."
                    ),
                    expectedOutcome=(
                        f"A carbon-driven rightsize of '{f.name}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_RIGHTSIZE),
                    correlationId=correlation_id,
                )
            )

    # 3. Fleet-level review when the total footprint is materially high.
    review_threshold = Decimal(str(settings.high_carbon_kg_threshold)) * Decimal("5")
    if total_kg_co2e >= review_threshold:
        proposals.append(
            RunbookProposal(
                runbookId=RB_REVIEW,
                target="fleet",
                rationale=(
                    f"Total footprint {total_kg_co2e} kgCO2e exceeds the review "
                    f"threshold {review_threshold} kgCO2e."
                ),
                expectedOutcome="A sustainability review of the fleet is proposed.",
                confirmationPhrase=_phrase(RB_REVIEW),
                correlationId=correlation_id,
            )
        )

    return proposals
