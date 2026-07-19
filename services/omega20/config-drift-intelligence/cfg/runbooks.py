"""PROPOSE-ONLY runbook builders for Config Drift Intelligence.

Config Drift Intelligence never reconciles, reverts, prunes, or applies config.
It PROPOSES gated runbooks:
  * RB-CFG-REVERT-IMMUTABLE-001   — an immutable key drifted (highest priority).
  * RB-CFG-RECONCILE-RESOURCE-001 — mutable keys hold the wrong value.
  * RB-CFG-ADOPT-DESIRED-001      — desired keys missing from the live state.
  * RB-CFG-PRUNE-UNMANAGED-001    — extra unmanaged keys present in the live state.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .models import ResourceDrift, RunbookProposal

RB_REVERT_IMMUTABLE = "RB-CFG-REVERT-IMMUTABLE-001"
RB_RECONCILE = "RB-CFG-RECONCILE-RESOURCE-001"
RB_ADOPT_DESIRED = "RB-CFG-ADOPT-DESIRED-001"
RB_PRUNE_UNMANAGED = "RB-CFG-PRUNE-UNMANAGED-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    resources: List[ResourceDrift],
    correlation_id: str,
    treat_extra_as_drift: bool,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for d in resources[:max_per_class]:
        target = f"{d.kind}/{d.namespace}/{d.name}"

        if d.immutable_violations:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_REVERT_IMMUTABLE,
                    target=target,
                    rationale="Immutable key(s) drifted: "
                    + ", ".join(d.immutable_violations),
                    expectedOutcome=(
                        f"Reverting the immutable field(s) of '{target}' to the "
                        "desired value is proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_REVERT_IMMUTABLE),
                    correlationId=correlation_id,
                )
            )

        if d.changed_keys:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_RECONCILE,
                    target=target,
                    rationale=f"{len(d.changed_keys)} field(s) differ from desired: "
                    + ", ".join(d.changed_keys),
                    expectedOutcome=(
                        f"Reconciling '{target}' back to its desired state is "
                        "proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_RECONCILE),
                    correlationId=correlation_id,
                )
            )

        if d.missing_keys:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_ADOPT_DESIRED,
                    target=target,
                    rationale=f"{len(d.missing_keys)} desired field(s) absent: "
                    + ", ".join(d.missing_keys),
                    expectedOutcome=(
                        f"Applying the missing desired field(s) to '{target}' is "
                        "proposed."
                    ),
                    confirmationPhrase=_phrase(RB_ADOPT_DESIRED),
                    correlationId=correlation_id,
                )
            )

        if treat_extra_as_drift and d.extra_keys:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_PRUNE_UNMANAGED,
                    target=target,
                    rationale=f"{len(d.extra_keys)} unmanaged field(s): "
                    + ", ".join(d.extra_keys),
                    expectedOutcome=(
                        f"Pruning the unmanaged field(s) from '{target}' is proposed "
                        "pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_PRUNE_UNMANAGED),
                    correlationId=correlation_id,
                )
            )

    return proposals
