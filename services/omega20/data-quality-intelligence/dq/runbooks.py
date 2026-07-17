"""PROPOSE-ONLY runbook builders for Data Quality Intelligence.

Data Quality Intelligence never quarantines a dataset, backfills, reconciles a
schema, or dedupes. It PROPOSES gated runbooks:
  * RB-DQ-QUARANTINE-DATASET-001 — dataset failing (removed-required / low score).
  * RB-DQ-BACKFILL-001           — stale or volume-deficient dataset.
  * RB-DQ-SCHEMA-RECONCILE-001   — schema drift detected.
  * RB-DQ-DEDUPE-001             — duplicate ratio over the ceiling.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .models import (
    DatasetQuality,
    DatasetStatus,
    DimensionStatus,
    RunbookProposal,
)

RB_QUARANTINE = "RB-DQ-QUARANTINE-DATASET-001"
RB_BACKFILL = "RB-DQ-BACKFILL-001"
RB_SCHEMA_RECONCILE = "RB-DQ-SCHEMA-RECONCILE-001"
RB_DEDUPE = "RB-DQ-DEDUPE-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    datasets: List[DatasetQuality],
    correlation_id: str,
    max_per_class: int = 50,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for q in datasets[:max_per_class]:
        target = f"{q.namespace}/{q.name}"

        if q.status == DatasetStatus.FAILING:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_QUARANTINE,
                    target=target,
                    rationale=(
                        f"Quality score {q.quality_score} with "
                        f"{q.schema_check.status.value} schema; dataset is failing."
                    ),
                    expectedOutcome=(
                        f"Quarantining dataset '{target}' from downstream consumers "
                        "is proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_QUARANTINE),
                    correlationId=correlation_id,
                )
            )

        if q.schema_drift.has_drift:
            detail = []
            if q.schema_drift.removed_required:
                detail.append(
                    "removed required: " + ", ".join(q.schema_drift.removed_required)
                )
            if q.schema_drift.type_changed:
                detail.append("type changed: " + ", ".join(q.schema_drift.type_changed))
            if q.schema_drift.added:
                detail.append("added: " + ", ".join(q.schema_drift.added))
            proposals.append(
                RunbookProposal(
                    runbookId=RB_SCHEMA_RECONCILE,
                    target=target,
                    rationale="Schema drift — " + "; ".join(detail),
                    expectedOutcome=(
                        f"Reconciling the schema of '{target}' with its contract "
                        "is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_SCHEMA_RECONCILE),
                    correlationId=correlation_id,
                )
            )

        if q.dedupe.status == DimensionStatus.FAIL:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_DEDUPE,
                    target=target,
                    rationale=q.dedupe.rationale,
                    expectedOutcome=(
                        f"A deduplication pass on '{target}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_DEDUPE),
                    correlationId=correlation_id,
                )
            )

        stale = q.freshness.status == DimensionStatus.FAIL
        thin = q.volume.status == DimensionStatus.FAIL
        if stale or thin:
            why = q.freshness.rationale if stale else q.volume.rationale
            proposals.append(
                RunbookProposal(
                    runbookId=RB_BACKFILL,
                    target=target,
                    rationale=why,
                    expectedOutcome=(
                        f"A backfill/refresh of '{target}' is proposed pending "
                        "human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_BACKFILL),
                    correlationId=correlation_id,
                )
            )

    return proposals
