"""Propose-only runbook recommendations.

This service NEVER executes a runbook. It emits :class:`RunbookProposal` records that a
human operator can choose to run via the gated ``runbooks_execute`` tool after supplying
the exact confirmation phrase. Proposals are de-duplicated per (target resource, runbook)
and capped per runbook class.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .config import Settings
from .models import GapType, ReadinessGap, RunbookProposal

_EXECUTION_TOOL = "runbooks_execute"

# Deterministic gap-type -> runbook mapping. Every gap that maps to a runbook can be
# remediated with a gated, human-confirmed action.
_RUNBOOK_BY_GAP: Dict[GapType, Tuple[str, str, str]] = {
    GapType.STALE_BACKUP: (
        "RB-DR-TRIGGER-BACKUP-001",
        "Backup is stale relative to its configured frequency.",
        "An on-demand backup is proposed to restore freshness.",
    ),
    GapType.RPO_BREACH: (
        "RB-DR-TIGHTEN-SCHEDULE-001",
        "Implied recovery point exceeds the RPO target.",
        "A tighter backup schedule is proposed to satisfy the RPO target.",
    ),
    GapType.NO_DRILL: (
        "RB-DR-SCHEDULE-DRILL-001",
        "No restore drill has been recorded.",
        "A restore drill is proposed to validate recoverability.",
    ),
    GapType.STALE_DRILL: (
        "RB-DR-SCHEDULE-DRILL-001",
        "The last restore drill is older than policy allows.",
        "A restore drill is proposed to re-validate recoverability.",
    ),
    GapType.NO_REPLICA: (
        "RB-DR-ADD-REPLICA-001",
        "No cross-region replica is configured.",
        "A replica region is proposed to enable rapid failover.",
    ),
    GapType.RTO_GAP: (
        "RB-DR-ADD-REPLICA-001",
        "RTO readiness is below the required floor.",
        "A replica region is proposed to close the RTO readiness gap.",
    ),
    GapType.RETENTION_SHORT: (
        "RB-DR-EXTEND-RETENTION-001",
        "Retention is shorter than the required window.",
        "An extended retention policy is proposed to meet the requirement.",
    ),
}


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def _resolve(gap: ReadinessGap) -> Optional[Tuple[str, str, str]]:
    return _RUNBOOK_BY_GAP.get(gap.gap_type)


def build_proposals(
    gaps: List[ReadinessGap], settings: Settings, correlation_id: str
) -> List[RunbookProposal]:
    """Build de-duplicated, capped, propose-only runbook recommendations."""

    proposals: List[RunbookProposal] = []
    seen: set[Tuple[str, str]] = set()
    per_class: Dict[str, int] = {}

    for gap in gaps:
        resolved = _resolve(gap)
        if resolved is None:
            continue
        runbook_id, rationale, expected = resolved

        dedup_key = (gap.resource_name, runbook_id)
        if dedup_key in seen:
            continue

        count = per_class.get(runbook_id, 0)
        if count >= settings.max_proposals_per_class:
            continue

        seen.add(dedup_key)
        per_class[runbook_id] = count + 1

        proposals.append(
            RunbookProposal(
                runbook_id=runbook_id,
                target=gap.resource_name,
                rationale=rationale,
                expected_outcome=expected,
                confirmation_phrase=_phrase(runbook_id),
                execution_tool=_EXECUTION_TOOL,
                correlation_id=correlation_id,
            )
        )

    return proposals
