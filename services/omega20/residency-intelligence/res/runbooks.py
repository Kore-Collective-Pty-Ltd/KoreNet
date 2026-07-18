"""PROPOSE-ONLY runbook builders.

Residency Intelligence never moves data, blocks a flow, or repins a replica.
It PROPOSES gated runbooks:
  * RB-RES-RELOCATE-DATASTORE-001      — store in a disallowed region or a
                                         sovereignty-violating jurisdiction.
  * RB-RES-PIN-REPLICATION-REGION-001  — replica region outside the allowed set.
  * RB-RES-BLOCK-CROSSBORDER-FLOW-001  — disallowed cross-border data flow.
  * RB-RES-RESIDENCY-REVIEW-001        — dataset lacking a residency policy.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import (
    ConformanceState,
    CrossBorderFlow,
    Finding,
    FlowDisposition,
    RunbookProposal,
    SovereigntyViolation,
    StoreConformance,
)

RB_RELOCATE = "RB-RES-RELOCATE-DATASTORE-001"
RB_PIN_REPLICATION = "RB-RES-PIN-REPLICATION-REGION-001"
RB_BLOCK_FLOW = "RB-RES-BLOCK-CROSSBORDER-FLOW-001"
RB_REVIEW = "RB-RES-RESIDENCY-REVIEW-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    stores: List[StoreConformance],
    findings: List[Finding],
    flows: List[CrossBorderFlow],
    violations: List[SovereigntyViolation],
    settings: Settings,
    correlation_id: str,
    max_per_class: int = 25,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    relocate_proposed: set[str] = set()

    # 1. Relocate data stores that violate sovereignty or region residency.
    for store in stores[:max_per_class]:
        needs_relocate = (
            store.state == ConformanceState.VIOLATING or not store.region_conformant
        )
        if not needs_relocate or store.name in relocate_proposed:
            continue
        relocate_proposed.add(store.name)
        proposals.append(
            RunbookProposal(
                runbookId=RB_RELOCATE,
                target=store.name,
                rationale=store.rationale,
                expectedOutcome=(
                    f"Relocating store '{store.name}' (dataset '{store.dataset}') "
                    f"out of '{store.region or 'unknown'}' into a compliant region "
                    "is proposed pending human confirmation."
                ),
                confirmationPhrase=_phrase(RB_RELOCATE),
                correlationId=correlation_id,
            )
        )

    # 2. Pin replication regions for stores with replication drift.
    for store in stores[:max_per_class]:
        if store.replication_conformant:
            continue
        proposals.append(
            RunbookProposal(
                runbookId=RB_PIN_REPLICATION,
                target=store.name,
                rationale=store.rationale,
                expectedOutcome=(
                    f"Pinning replication for store '{store.name}' to the allowed "
                    "replication regions is proposed pending human confirmation."
                ),
                confirmationPhrase=_phrase(RB_PIN_REPLICATION),
                correlationId=correlation_id,
            )
        )

    # 3. Block disallowed cross-border data flows.
    for flow in flows[:max_per_class]:
        if flow.disposition != FlowDisposition.CROSS_BORDER_DISALLOWED:
            continue
        proposals.append(
            RunbookProposal(
                runbookId=RB_BLOCK_FLOW,
                target=flow.name,
                rationale=flow.rationale,
                expectedOutcome=(
                    f"Blocking cross-border flow '{flow.name}' from "
                    f"{flow.source_jurisdiction or flow.source_region} to "
                    f"{flow.dest_jurisdiction or flow.dest_region} is proposed "
                    "pending human confirmation."
                ),
                confirmationPhrase=_phrase(RB_BLOCK_FLOW),
                correlationId=correlation_id,
            )
        )

    # 4. Request a residency review for datasets lacking a policy.
    review_proposed: set[str] = set()
    for finding in findings[:max_per_class]:
        if finding.code != "MISSING_POLICY" or finding.dataset in review_proposed:
            continue
        review_proposed.add(finding.dataset)
        proposals.append(
            RunbookProposal(
                runbookId=RB_REVIEW,
                target=finding.dataset,
                rationale=finding.detail,
                expectedOutcome=(
                    f"A residency policy review for dataset '{finding.dataset}' "
                    "is proposed pending human confirmation."
                ),
                confirmationPhrase=_phrase(RB_REVIEW),
                correlationId=correlation_id,
            )
        )

    return proposals
