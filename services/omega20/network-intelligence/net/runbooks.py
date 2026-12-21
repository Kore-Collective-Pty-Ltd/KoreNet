"""PROPOSE-ONLY runbook builders for Network Path Intelligence.

Network Intelligence never opens a path, blocks egress, edits an NSG, or
changes a route. It PROPOSES gated runbooks:
  * RB-NET-OPEN-REQUIRED-PATH-001 — a required path is blocked.
  * RB-NET-BLOCK-EGRESS-001       — allowed public egress not allowlisted.
  * RB-NET-TIGHTEN-NSG-001        — NSG drift or over-permissive allow.
  * RB-NET-FIX-ROUTE-001          — route (UDR) drift.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .models import PathStatus, RunbookProposal

RB_OPEN_REQUIRED = "RB-NET-OPEN-REQUIRED-PATH-001"
RB_BLOCK_EGRESS = "RB-NET-BLOCK-EGRESS-001"
RB_TIGHTEN_NSG = "RB-NET-TIGHTEN-NSG-001"
RB_FIX_ROUTE = "RB-NET-FIX-ROUTE-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    paths: List[PathStatus],
    nsg_drift: List[str],
    route_drift: List[str],
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for s in paths[:max_per_class]:
        target = f"{s.source}->{s.dest}:{s.port}"
        if s.blocked_required:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_OPEN_REQUIRED,
                    target=target,
                    rationale=s.rationale,
                    expectedOutcome=(
                        f"Opening the required path '{target}' is proposed pending "
                        "human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_OPEN_REQUIRED),
                    correlationId=correlation_id,
                )
            )
        if s.egress_exposed:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_BLOCK_EGRESS,
                    target=target,
                    rationale=s.rationale,
                    expectedOutcome=(
                        f"Blocking un-allowlisted public egress '{target}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_BLOCK_EGRESS),
                    correlationId=correlation_id,
                )
            )
        if s.unexpected_allow:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_TIGHTEN_NSG,
                    target=target,
                    rationale=s.rationale,
                    expectedOutcome=(
                        f"Tightening the NSG to remove over-permissive '{target}' is "
                        "proposed."
                    ),
                    confirmationPhrase=_phrase(RB_TIGHTEN_NSG),
                    correlationId=correlation_id,
                )
            )

    for drift in nsg_drift[:max_per_class]:
        proposals.append(
            RunbookProposal(
                runbookId=RB_TIGHTEN_NSG,
                target=drift.split(":", 1)[0],
                rationale=f"NSG drift from baseline ({drift}).",
                expectedOutcome=(
                    f"Reconciling NSG rule '{drift.split(':', 1)[0]}' to baseline is "
                    "proposed."
                ),
                confirmationPhrase=_phrase(RB_TIGHTEN_NSG),
                correlationId=correlation_id,
            )
        )

    for drift in route_drift[:max_per_class]:
        proposals.append(
            RunbookProposal(
                runbookId=RB_FIX_ROUTE,
                target=drift.split(":", 1)[0],
                rationale=f"Route drift from baseline ({drift}).",
                expectedOutcome=(
                    f"Restoring route '{drift.split(':', 1)[0]}' to its baseline "
                    "next-hop is proposed."
                ),
                confirmationPhrase=_phrase(RB_FIX_ROUTE),
                correlationId=correlation_id,
            )
        )

    return proposals
