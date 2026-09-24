"""PROPOSE-ONLY runbook builders for Data Residency & Sovereignty Intelligence.

Residency Intelligence never migrates an asset, blocks a flow, attaches a
policy, or pins a region. It PROPOSES gated runbooks:
  * RB-RES-MIGRATE-ASSET-001    — region-of-record violation or out-of-boundary
                                   replication (data outside the allowed zone).
  * RB-RES-BLOCK-CROSSBORDER-001 — cross-border flow(s) to disallowed zones.
  * RB-RES-ATTACH-POLICY-001    — residency-requiring asset with no policy.
  * RB-RES-PIN-REGION-001       — residency-requiring asset with no pinned
                                   region-of-record.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .models import AssetResidency, RunbookProposal

RB_MIGRATE = "RB-RES-MIGRATE-ASSET-001"
RB_BLOCK_CROSSBORDER = "RB-RES-BLOCK-CROSSBORDER-001"
RB_ATTACH_POLICY = "RB-RES-ATTACH-POLICY-001"
RB_PIN_REGION = "RB-RES-PIN-REGION-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    assets: List[AssetResidency],
    correlation_id: str,
    max_per_class: int = 50,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for a in assets[:max_per_class]:
        target = f"{a.namespace}/{a.name}"

        if a.region_of_record_violation or a.out_of_boundary_regions:
            detail = []
            if a.region_of_record_violation:
                detail.append(
                    f"region-of-record '{a.region_of_record}' outside the allowed set"
                )
            if a.out_of_boundary_regions:
                detail.append(
                    "out-of-boundary replicas: " + ", ".join(a.out_of_boundary_regions)
                )
            proposals.append(
                RunbookProposal(
                    runbookId=RB_MIGRATE,
                    target=target,
                    rationale="; ".join(detail),
                    expectedOutcome=(
                        f"Migrating asset '{target}' to a compliant residency zone "
                        "is proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_MIGRATE),
                    correlationId=correlation_id,
                )
            )

        if a.cross_border_regions:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_BLOCK_CROSSBORDER,
                    target=target,
                    rationale="cross-border flow(s) to: "
                    + ", ".join(a.cross_border_regions),
                    expectedOutcome=(
                        f"Blocking/rerouting the disallowed cross-border flow(s) of "
                        f"'{target}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_BLOCK_CROSSBORDER),
                    correlationId=correlation_id,
                )
            )

        if a.policy_gap:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_ATTACH_POLICY,
                    target=target,
                    rationale=(
                        f"{a.classification} asset has no residency policy attached."
                    ),
                    expectedOutcome=(
                        f"Attaching a residency policy to '{target}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_ATTACH_POLICY),
                    correlationId=correlation_id,
                )
            )

        if a.region_unpinned and not a.region_of_record_violation:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_PIN_REGION,
                    target=target,
                    rationale=(
                        f"{a.classification} asset has no pinned region-of-record."
                    ),
                    expectedOutcome=(
                        f"Pinning a compliant region-of-record for '{target}' is "
                        "proposed."
                    ),
                    confirmationPhrase=_phrase(RB_PIN_REGION),
                    correlationId=correlation_id,
                )
            )

    return proposals
