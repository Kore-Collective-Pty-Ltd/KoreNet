"""PROPOSE-ONLY runbook builders.

Data Quality Intelligence never backfills, quarantines, deduplicates, or edits a
schema. It PROPOSES gated runbooks, one per distinct quality failure:
  * RB-DQ-BACKFILL-FRESHNESS-001   — dataset stale past its freshness SLA.
  * RB-DQ-INVESTIGATE-NULLS-001    — per-column null ratio anomaly.
  * RB-DQ-DEDUP-DATASET-001        — duplicate ratio anomaly.
  * RB-DQ-RECONCILE-SCHEMA-001     — schema drift vs the expected schema.
  * RB-DQ-QUARANTINE-DATASET-001   — completeness below the floor.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import Dict, List

from .config import Settings
from .models import (
    DatasetQuality,
    FindingKind,
    RunbookProposal,
)

RB_BACKFILL = "RB-DQ-BACKFILL-FRESHNESS-001"
RB_NULLS = "RB-DQ-INVESTIGATE-NULLS-001"
RB_DEDUP = "RB-DQ-DEDUP-DATASET-001"
RB_SCHEMA = "RB-DQ-RECONCILE-SCHEMA-001"
RB_QUARANTINE = "RB-DQ-QUARANTINE-DATASET-001"

_KIND_TO_RUNBOOK: Dict[FindingKind, str] = {
    FindingKind.FRESHNESS: RB_BACKFILL,
    FindingKind.NULL_ANOMALY: RB_NULLS,
    FindingKind.DUPLICATE_ANOMALY: RB_DEDUP,
    FindingKind.SCHEMA_DRIFT: RB_SCHEMA,
    FindingKind.COMPLETENESS: RB_QUARANTINE,
}


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    datasets: List[DatasetQuality],
    settings: Settings,
    correlation_id: str,
    max_proposals: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    # One proposal per (dataset, runbook) — only for HIGH-severity findings, so
    # transient DEGRADED (MEDIUM) signals do not generate remediation churn.
    seen: set[tuple[str, str]] = set()
    for dq in datasets:
        for finding in dq.findings:
            if finding.severity != "HIGH":
                continue
            runbook_id = _KIND_TO_RUNBOOK.get(finding.kind)
            if runbook_id is None:
                continue
            key = (dq.dataset, runbook_id)
            if key in seen:
                continue
            seen.add(key)
            target = f"{dq.domain}/{dq.dataset}"
            proposals.append(
                RunbookProposal(
                    runbookId=runbook_id,
                    target=target,
                    rationale=finding.rationale,
                    expectedOutcome=(
                        f"Remediation of '{target}' ({finding.kind.value}) is "
                        "proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(runbook_id),
                    correlationId=correlation_id,
                )
            )
            if len(proposals) >= max_proposals:
                return proposals
    return proposals
