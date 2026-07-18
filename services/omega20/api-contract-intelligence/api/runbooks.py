"""PROPOSE-ONLY runbook builders for API Contract Intelligence.

API Contract Intelligence never blocks a release, bumps a version, notifies a
consumer, or enforces a sunset. It PROPOSES gated runbooks:
  * RB-API-BLOCK-BREAKING-CHANGE-001 — breaking change impacting live consumers.
  * RB-API-VERSION-BUMP-001          — breaking change present (major bump owed).
  * RB-API-NOTIFY-CONSUMERS-001      — breaking/deprecating change with consumers.
  * RB-API-ENFORCE-SUNSET-001        — deprecation past its sunset date.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .models import (
    ChangeType,
    Deprecation,
    OperationChange,
    RunbookProposal,
)

RB_BLOCK_BREAKING = "RB-API-BLOCK-BREAKING-CHANGE-001"
RB_VERSION_BUMP = "RB-API-VERSION-BUMP-001"
RB_NOTIFY_CONSUMERS = "RB-API-NOTIFY-CONSUMERS-001"
RB_ENFORCE_SUNSET = "RB-API-ENFORCE-SUNSET-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    changes: List[OperationChange],
    deprecations: List[Deprecation],
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    breaking = [c for c in changes if c.change_type == ChangeType.BREAKING]

    # A single version-bump proposal for the whole surface when breaking.
    if breaking:
        proposals.append(
            RunbookProposal(
                runbookId=RB_VERSION_BUMP,
                target="api-surface",
                rationale=(
                    f"{len(breaking)} breaking change(s) detected; a major API "
                    "version bump is required before release."
                ),
                expectedOutcome=(
                    "Cutting a new major API version for the breaking surface is "
                    "proposed pending human confirmation."
                ),
                confirmationPhrase=_phrase(RB_VERSION_BUMP),
                correlationId=correlation_id,
            )
        )

    for c in breaking[:max_per_class]:
        target = f"{c.operation_id} [{c.method} {c.path}]"
        if c.impacted_consumers:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_BLOCK_BREAKING,
                    target=target,
                    rationale=(
                        c.rationale
                        + f"; impacts {len(c.impacted_consumers)} consumer(s): "
                        + ", ".join(c.impacted_consumers)
                    ),
                    expectedOutcome=(
                        f"Blocking the breaking change to '{c.operation_id}' from "
                        "release is proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_BLOCK_BREAKING),
                    correlationId=correlation_id,
                )
            )
            proposals.append(
                RunbookProposal(
                    runbookId=RB_NOTIFY_CONSUMERS,
                    target=target,
                    rationale="Consumers on a breaking path: "
                    + ", ".join(c.impacted_consumers),
                    expectedOutcome=(
                        f"Notifying the {len(c.impacted_consumers)} impacted "
                        f"consumer(s) of the '{c.operation_id}' change is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_NOTIFY_CONSUMERS),
                    correlationId=correlation_id,
                )
            )

    for d in deprecations[:max_per_class]:
        if d.impacted_consumers:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_NOTIFY_CONSUMERS,
                    target=d.operation_id,
                    rationale=(
                        f"Deprecated operation still used by: "
                        + ", ".join(d.impacted_consumers)
                    ),
                    expectedOutcome=(
                        f"Notifying consumers of deprecated '{d.operation_id}' is "
                        "proposed."
                    ),
                    confirmationPhrase=_phrase(RB_NOTIFY_CONSUMERS),
                    correlationId=correlation_id,
                )
            )
        if d.overdue:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_ENFORCE_SUNSET,
                    target=d.operation_id,
                    rationale=(
                        f"Operation '{d.operation_id}' is past its sunset date "
                        f"({d.sunset_date})."
                    ),
                    expectedOutcome=(
                        f"Enforcing the sunset (removal) of '{d.operation_id}' is "
                        "proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_ENFORCE_SUNSET),
                    correlationId=correlation_id,
                )
            )

    return proposals
