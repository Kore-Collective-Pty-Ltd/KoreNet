"""PROPOSE-ONLY runbook builders.

Capacity Intelligence never scales a node pool, edits an HPA, or changes a
resource request. It PROPOSES gated runbooks:
  * RB-CAP-SCALE-NODEPOOL-UP-001    — node pool saturated / forecast to saturate.
  * RB-CAP-SCALE-NODEPOOL-DOWN-001  — node pool heavily under-utilised.
  * RB-CAP-TUNE-HPA-001             — HPA min/max mis-sized.
  * RB-CAP-RIGHTSIZE-REQUESTS-001   — workload over/under-provisioned.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import (
    HpaRecommendation,
    NodePoolStatus,
    ProvisioningState,
    RunbookProposal,
    SaturationForecast,
    ScaleAction,
    WorkloadHeadroom,
)

RB_SCALE_UP = "RB-CAP-SCALE-NODEPOOL-UP-001"
RB_SCALE_DOWN = "RB-CAP-SCALE-NODEPOOL-DOWN-001"
RB_TUNE_HPA = "RB-CAP-TUNE-HPA-001"
RB_RIGHTSIZE = "RB-CAP-RIGHTSIZE-REQUESTS-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    headroom: List[WorkloadHeadroom],
    hpa_recs: List[HpaRecommendation],
    node_pools: List[NodePoolStatus],
    forecasts: List[SaturationForecast],
    settings: Settings,
    correlation_id: str,
    max_per_class: int = 25,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    up_proposed: set[str] = set()

    # 1. Node-pool scale actions.
    for ns in node_pools[:max_per_class]:
        if ns.scale_action == ScaleAction.SCALE_UP:
            up_proposed.add(ns.pool)
            proposals.append(
                RunbookProposal(
                    runbookId=RB_SCALE_UP,
                    target=ns.pool,
                    rationale=ns.rationale,
                    expectedOutcome=(
                        f"Scaling pool '{ns.pool}' from {ns.node_count} to "
                        f"{ns.recommended_node_count} nodes is proposed pending "
                        "human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_SCALE_UP),
                    correlationId=correlation_id,
                )
            )
        elif ns.scale_action == ScaleAction.SCALE_DOWN:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_SCALE_DOWN,
                    target=ns.pool,
                    rationale=ns.rationale,
                    expectedOutcome=(
                        f"Consolidating pool '{ns.pool}' from {ns.node_count} to "
                        f"{ns.recommended_node_count} nodes is proposed pending "
                        "human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_SCALE_DOWN),
                    correlationId=correlation_id,
                )
            )

    # 2. Forecast-to-saturate pools not already scaling up.
    for f in forecasts[:max_per_class]:
        if f.saturation_within_horizon and f.pool not in up_proposed:
            up_proposed.add(f.pool)
            when = (
                f"in ~{f.days_to_saturation} days"
                if f.days_to_saturation is not None
                else "within the horizon"
            )
            proposals.append(
                RunbookProposal(
                    runbookId=RB_SCALE_UP,
                    target=f.pool,
                    rationale=(
                        f"Pool '{f.pool}' binding saturation is forecast to reach "
                        f"the ceiling {when} at {f.growth_rate_daily:.1%}/day growth."
                    ),
                    expectedOutcome=(
                        f"A pre-emptive scale-up of pool '{f.pool}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_SCALE_UP),
                    correlationId=correlation_id,
                )
            )

    # 3. HPA retune.
    for h in hpa_recs[:max_per_class]:
        proposals.append(
            RunbookProposal(
                runbookId=RB_TUNE_HPA,
                target=f"{h.namespace}/{h.name}",
                rationale=h.rationale,
                expectedOutcome=(
                    f"Retuning HPA for '{h.name}' from {h.current_min}/{h.current_max} "
                    f"to {h.recommended_min}/{h.recommended_max} is proposed."
                ),
                confirmationPhrase=_phrase(RB_TUNE_HPA),
                correlationId=correlation_id,
            )
        )

    # 4. Rightsize over/under-provisioned workloads.
    for hd in headroom[:max_per_class]:
        if hd.state == ProvisioningState.HEALTHY:
            continue
        proposals.append(
            RunbookProposal(
                runbookId=RB_RIGHTSIZE,
                target=f"{hd.namespace}/{hd.name}",
                rationale=hd.rationale,
                expectedOutcome=(
                    f"Adjusting resource requests for '{hd.name}' ({hd.state.value}) "
                    "is proposed pending human confirmation."
                ),
                confirmationPhrase=_phrase(RB_RIGHTSIZE),
                correlationId=correlation_id,
            )
        )

    return proposals
