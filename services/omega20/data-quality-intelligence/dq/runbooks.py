"""PROPOSE-ONLY runbook builders.

Data Quality Intelligence never quarantines a dataset, edits a schema, or
backfills. It PROPOSES gated runbooks:
  * RB-DQ-FRESHNESS-ALERT-001     — a dataset is stale past its SLA.
  * RB-DQ-COMPLETENESS-ALERT-001  — a dataset is below the completeness floor.
  * RB-DQ-SCHEMA-DRIFT-ALERT-001  — an observed dtype differs from expected.
  * RB-DQ-QUARANTINE-DATASET-001  — a severe null/dup anomaly on a dataset.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .models import (
    ColumnQuality,
    ColumnQualityState,
    CompletenessStatus,
    FreshnessStatus,
    RunbookProposal,
    SchemaDrift,
    Severity,
)

RB_FRESHNESS = "RB-DQ-FRESHNESS-ALERT-001"
RB_COMPLETENESS = "RB-DQ-COMPLETENESS-ALERT-001"
RB_SCHEMA_DRIFT = "RB-DQ-SCHEMA-DRIFT-ALERT-001"
RB_QUARANTINE = "RB-DQ-QUARANTINE-DATASET-001"

_SEVERE = {Severity.HIGH, Severity.CRITICAL}


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    freshness: List[FreshnessStatus],
    completeness: List[CompletenessStatus],
    columns: List[ColumnQuality],
    drift: List[SchemaDrift],
    correlation_id: str,
    max_per_class: int = 50,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for f in freshness[:max_per_class]:
        if f.stale:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_FRESHNESS,
                    target=f.dataset,
                    rationale=(
                        f"Dataset '{f.dataset}' is {f.staleness_ratio}x its "
                        f"{f.expected_interval_minutes}m freshness SLA "
                        f"(age {f.age_minutes}m, {f.severity.value})."
                    ),
                    expectedOutcome=(
                        f"A freshness alert/backfill for '{f.dataset}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_FRESHNESS),
                    correlationId=correlation_id,
                )
            )

    for c in completeness[:max_per_class]:
        if c.incomplete:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_COMPLETENESS,
                    target=c.dataset,
                    rationale=(
                        f"Dataset '{c.dataset}' completeness {c.completeness_ratio:.2%} "
                        f"({c.row_count}/{c.expected_row_count} rows) below floor."
                    ),
                    expectedOutcome=(
                        f"A completeness alert/re-ingest for '{c.dataset}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_COMPLETENESS),
                    correlationId=correlation_id,
                )
            )

    for s in drift[:max_per_class]:
        proposals.append(
            RunbookProposal(
                runbookId=RB_SCHEMA_DRIFT,
                target=f"{s.dataset}.{s.column}",
                rationale=(
                    f"Column '{s.dataset}.{s.column}' dtype drifted from "
                    f"'{s.expected_dtype}' to '{s.actual_dtype}'."
                ),
                expectedOutcome=(
                    f"A schema-drift alert for '{s.dataset}.{s.column}' is proposed."
                ),
                confirmationPhrase=_phrase(RB_SCHEMA_DRIFT),
                correlationId=correlation_id,
            )
        )

    # Severe null/dup anomalies -> propose quarantining the dataset (deduped).
    quarantined: set[str] = set()
    for col in columns[:max_per_class]:
        if (
            col.state != ColumnQualityState.HEALTHY
            and col.severity in _SEVERE
            and col.dataset not in quarantined
        ):
            quarantined.add(col.dataset)
            proposals.append(
                RunbookProposal(
                    runbookId=RB_QUARANTINE,
                    target=col.dataset,
                    rationale=(
                        f"Dataset '{col.dataset}' has a {col.severity.value} "
                        f"{col.state.value} on column '{col.column}': {col.rationale}"
                    ),
                    expectedOutcome=(
                        f"Quarantining dataset '{col.dataset}' pending human "
                        "confirmation is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_QUARANTINE),
                    correlationId=correlation_id,
                )
            )

    return proposals
