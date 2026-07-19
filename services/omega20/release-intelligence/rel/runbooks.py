"""Propose-only, LICK-signed runbook proposals for release-train orchestration.

These proposals NEVER execute. Each carries the exact confirmation phrase a
human operator must supply to `runbooks_execute`; execution remains gated
behind the confirmation phrase + PNR preflight for every agent.
"""

from __future__ import annotations

from typing import List

from .models import (
    ChangeCollision,
    RunbookProposal,
    ServiceReadiness,
    ServiceStatus,
)

RB_SCHEDULE_TRAIN = "RB-REL-SCHEDULE-TRAIN-001"
RB_HOLD_SERVICE = "RB-REL-HOLD-SERVICE-001"
RB_RESOLVE_COLLISION = "RB-REL-RESOLVE-COLLISION-001"
RB_EXTEND_FREEZE = "RB-REL-EXTEND-FREEZE-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    train_name: str,
    services: List[ServiceReadiness],
    collisions: List[ChangeCollision],
    correlation_id: str,
    max_per_class: int = 50,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    all_ready = bool(services) and all(
        r.status == ServiceStatus.READY for r in services
    )
    if all_ready and not collisions:
        proposals.append(
            RunbookProposal(
                runbookId=RB_SCHEDULE_TRAIN,
                target=train_name,
                rationale=(
                    f"All {len(services)} service(s) in train '{train_name}' are "
                    "READY and no change collisions were detected."
                ),
                expectedOutcome=(
                    "Operator reviews and schedules the release train for its "
                    "planned window."
                ),
                confirmationPhrase=_phrase(RB_SCHEDULE_TRAIN),
                correlationId=correlation_id,
            )
        )

    holds = 0
    freezes = 0
    for r in services:
        if r.status == ServiceStatus.BLOCKED and holds < max_per_class:
            holds += 1
            proposals.append(
                RunbookProposal(
                    runbookId=RB_HOLD_SERVICE,
                    target=r.name,
                    rationale=(
                        f"Service '{r.name}' is BLOCKED "
                        f"(readiness {r.readiness_score})."
                    ),
                    expectedOutcome=(
                        "Operator reviews and holds the service out of the train "
                        "until it reaches READY."
                    ),
                    confirmationPhrase=_phrase(RB_HOLD_SERVICE),
                    correlationId=correlation_id,
                )
            )
        if r.freeze.status.value == "FAIL" and freezes < max_per_class:
            freezes += 1
            proposals.append(
                RunbookProposal(
                    runbookId=RB_EXTEND_FREEZE,
                    target=r.name,
                    rationale=(
                        f"Service '{r.name}' is inside a change-freeze window: "
                        f"{r.freeze.rationale}"
                    ),
                    expectedOutcome=(
                        "Operator reviews and confirms/extends the freeze so the "
                        "service does not ship in this train."
                    ),
                    confirmationPhrase=_phrase(RB_EXTEND_FREEZE),
                    correlationId=correlation_id,
                )
            )

    for idx, collision in enumerate(collisions):
        if idx >= max_per_class:
            break
        proposals.append(
            RunbookProposal(
                runbookId=RB_RESOLVE_COLLISION,
                target=collision.interface,
                rationale=(
                    f"Change collision on '{collision.interface}' "
                    f"({collision.severity}): "
                    + ", ".join(collision.services)
                    + " all touch it in this train."
                ),
                expectedOutcome=(
                    "Operator reviews and sequences/coordinates the changes to the "
                    "shared interface before scheduling."
                ),
                confirmationPhrase=_phrase(RB_RESOLVE_COLLISION),
                correlationId=correlation_id,
            )
        )

    return proposals
