"""Propose-only runbook builder.

Coverage gaps are mapped to remediation runbook *proposals*. This service NEVER
executes a runbook; each proposal carries the exact confirmation phrase a human
operator must supply to ``runbooks_execute``. Proposals are de-duplicated per
(entity, runbook) and capped per class.

Only four gap classes have a dedicated remediation runbook:

* ``MISSING_PILLAR`` (traces)   → ``RB-OBS-ADD-TRACING-001``
* ``MISSING_PILLAR`` (logs)     → ``RB-OBS-BACKFILL-LOGS-001``
* ``ALERTING_BLINDSPOT``        → ``RB-OBS-ADD-ALERT-RULE-001``
* ``DASHBOARD_GAP``             → ``RB-OBS-ADD-DASHBOARD-001``

Missing-metrics pillars, probe gaps and orphan signals are surfaced as gaps but have
no dedicated runbook (a deliberate deviation — see the service README).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .config import Settings
from .models import CoverageGap, GapType, RunbookProposal

_RB_ADD_TRACING = "RB-OBS-ADD-TRACING-001"
_RB_BACKFILL_LOGS = "RB-OBS-BACKFILL-LOGS-001"
_RB_ADD_ALERT_RULE = "RB-OBS-ADD-ALERT-RULE-001"
_RB_ADD_DASHBOARD = "RB-OBS-ADD-DASHBOARD-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def _resolve(gap: CoverageGap) -> Optional[Tuple[str, str, str]]:
    """Map a gap to (runbook_id, rationale, expected_outcome) or None."""

    if gap.gap_type == GapType.MISSING_PILLAR and gap.pillar == "traces":
        return (
            _RB_ADD_TRACING,
            f"{gap.entity_name} emits no distributed traces.",
            "OpenTelemetry tracing instrumented and exporting for the entity.",
        )
    if gap.gap_type == GapType.MISSING_PILLAR and gap.pillar == "logs":
        return (
            _RB_BACKFILL_LOGS,
            f"{gap.entity_name} emits no structured logs.",
            "Structured log shipping enabled and flowing to the log store.",
        )
    if gap.gap_type == GapType.ALERTING_BLINDSPOT:
        return (
            _RB_ADD_ALERT_RULE,
            f"{gap.entity_name} has telemetry but no alert rule (paging blindspot).",
            "Alert rule created and bound to the entity's key signals.",
        )
    if gap.gap_type == GapType.DASHBOARD_GAP:
        return (
            _RB_ADD_DASHBOARD,
            f"{gap.entity_name} has telemetry but no dashboard.",
            "Dashboard provisioned for the entity's key signals.",
        )
    return None


def build_proposals(
    gaps: List[CoverageGap], settings: Settings, correlation_id: str
) -> List[RunbookProposal]:
    """Build de-duplicated, capped runbook proposals for the given gaps."""

    proposals: List[RunbookProposal] = []
    seen: set[Tuple[str, str]] = set()
    per_class_counts: Dict[str, int] = {}

    for gap in gaps:
        resolved = _resolve(gap)
        if resolved is None:
            continue
        runbook_id, rationale, expected = resolved

        key = (gap.entity_name, runbook_id)
        if key in seen:
            continue

        count = per_class_counts.get(runbook_id, 0)
        if count >= settings.max_proposals_per_class:
            continue

        seen.add(key)
        per_class_counts[runbook_id] = count + 1
        proposals.append(
            RunbookProposal(
                runbook_id=runbook_id,
                target=gap.entity_name,
                rationale=rationale,
                expected_outcome=expected,
                confirmation_phrase=_phrase(runbook_id),
                execution_tool="runbooks_execute",
                correlation_id=correlation_id,
            )
        )

    return proposals
