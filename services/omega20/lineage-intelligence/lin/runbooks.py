"""Propose-only runbook construction for lineage gaps.

Maps remediable lineage gap types to governed KoreNet runbooks. This module
NEVER executes anything: it only builds :class:`RunbookProposal` objects that
carry the exact confirmation phrase a human operator must supply to the
runbook-executor. Stale-propagation and single-point-dependency gaps are
advisory only and intentionally have no automated remediation runbook.
"""

from __future__ import annotations

from typing import Dict, List, Set, Tuple

from .config import Settings
from .models import GapType, LineageGap, RunbookProposal

# gap type -> (runbook_id, rationale, expected_outcome)
_RUNBOOK_BY_GAP: Dict[GapType, Tuple[str, str, str]] = {
    GapType.ORPHAN_SOURCE: (
        "RB-LIN-ARCHIVE-ORPHAN-001",
        "Asset has no upstream lineage and is not a recognised source; it is a "
        "candidate orphan dataset.",
        "The orphan asset is reviewed and archived (or a source lineage edge is "
        "registered) after operator confirmation.",
    ),
    GapType.ORPHAN_SINK: (
        "RB-LIN-DEPRECATE-UNUSED-001",
        "Asset has no downstream consumers and is not a recognised terminal "
        "output; it may be unused.",
        "The unused sink asset is reviewed and deprecated after operator "
        "confirmation.",
    ),
    GapType.BROKEN_LINEAGE: (
        "RB-LIN-BACKFILL-UPSTREAM-001",
        "Asset references a lineage neighbour that is absent from the "
        "inventory; the lineage graph is broken.",
        "The missing upstream is backfilled or the dangling edge is corrected "
        "after operator confirmation.",
    ),
    GapType.UNDOCUMENTED: (
        "RB-LIN-DOCUMENT-LINEAGE-001",
        "Asset is undocumented; its lineage and ownership metadata are " "incomplete.",
        "Documentation and ownership metadata are registered for the asset "
        "after operator confirmation.",
    ),
}


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    gaps: List[LineageGap],
    settings: Settings,
    correlation_id: str,
) -> List[RunbookProposal]:
    """Build deduplicated, capped propose-only runbook proposals from gaps."""

    proposals: List[RunbookProposal] = []
    seen: Set[Tuple[str, str]] = set()
    per_class: Dict[str, int] = {}
    cap = settings.max_proposals_per_class

    for gap in gaps:
        mapping = _RUNBOOK_BY_GAP.get(gap.gap_type)
        if mapping is None:
            continue
        runbook_id, rationale, expected_outcome = mapping
        target = gap.asset_id
        key = (target, runbook_id)
        if key in seen:
            continue
        if per_class.get(runbook_id, 0) >= cap:
            continue
        seen.add(key)
        per_class[runbook_id] = per_class.get(runbook_id, 0) + 1
        proposals.append(
            RunbookProposal(
                runbook_id=runbook_id,
                target=target,
                rationale=rationale,
                expected_outcome=expected_outcome,
                confirmation_phrase=_phrase(runbook_id),
                execution_tool="runbooks_execute",
                correlation_id=correlation_id,
            )
        )

    return proposals
