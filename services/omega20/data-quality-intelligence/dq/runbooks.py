"""PROPOSE-ONLY runbook builders.

Data Quality Intelligence never refreshes, backfills, dedupes, or alters a
dataset. It PROPOSES gated runbooks:
  * RB-DQ-REFRESH-DATASET-001    — dataset stale past its freshness SLA.
  * RB-DQ-SCHEMA-RECONCILE-001   — column dtype drifted from expected.
  * RB-DQ-BACKFILL-NULLS-001     — column incomplete or null-rate spiked.
  * RB-DQ-DEDUPE-DATASET-001     — column duplicate rate above ceiling.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import ColumnIssue, DatasetReport, FreshnessState, RunbookProposal

RB_REFRESH = "RB-DQ-REFRESH-DATASET-001"
RB_SCHEMA = "RB-DQ-SCHEMA-RECONCILE-001"
RB_BACKFILL = "RB-DQ-BACKFILL-NULLS-001"
RB_DEDUPE = "RB-DQ-DEDUPE-DATASET-001"

_ISSUE_RUNBOOK = {
    ColumnIssue.SCHEMA_DRIFT: RB_SCHEMA,
    ColumnIssue.NULL_SPIKE: RB_BACKFILL,
    ColumnIssue.INCOMPLETE: RB_BACKFILL,
    ColumnIssue.DUPLICATE: RB_DEDUPE,
}


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    reports: List[DatasetReport],
    settings: Settings,
    correlation_id: str,
    max_per_class: int = 25,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for report in reports:
        # 1. Stale dataset -> refresh proposal.
        if report.freshness_state == FreshnessState.STALE:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_REFRESH,
                    target=report.dataset,
                    rationale=(
                        f"Dataset '{report.dataset}' age {report.age_hours}h is "
                        f"at/above its freshness SLA {report.sla_hours}h."
                    ),
                    expectedOutcome=(
                        f"A refresh of dataset '{report.dataset}' is proposed "
                        "pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_REFRESH),
                    correlationId=correlation_id,
                )
            )

        # 2. One proposal per distinct column-issue runbook (dedup by runbook).
        seen: set[str] = set()
        for finding in report.findings[:max_per_class]:
            runbook = _ISSUE_RUNBOOK.get(finding.issue)
            if runbook is None or runbook in seen:
                continue
            seen.add(runbook)
            proposals.append(
                RunbookProposal(
                    runbookId=runbook,
                    target=f"{report.dataset}.{finding.column}",
                    rationale=finding.rationale,
                    expectedOutcome=(
                        f"A remediation of '{report.dataset}.{finding.column}' "
                        f"({finding.issue.value}) is proposed pending human "
                        "confirmation."
                    ),
                    confirmationPhrase=_phrase(runbook),
                    correlationId=correlation_id,
                )
            )

    return proposals
