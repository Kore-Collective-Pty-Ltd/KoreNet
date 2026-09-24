"""Propose-only runbook recommendations derived from detected patterns.

Each pattern maps to exactly one KoreNet runbook identifier. Proposals are *proposals* —
they carry the exact confirmation phrase the runbook executor demands and name
``runbooks_execute`` as the execution tool, but this service never executes anything.
Proposals are de-duplicated per (target, runbook) and capped per runbook class.
"""

from __future__ import annotations

from typing import Dict, List

from .config import Settings
from .models import IncidentPattern, PatternType, RunbookProposal

_RUNBOOK_ADD_AUTOMATION = "RB-IPI-ADD-AUTOMATION-001"
_RUNBOOK_ADD_RUNBOOK = "RB-IPI-ADD-RUNBOOK-001"
_RUNBOOK_TUNE_ALERT = "RB-IPI-TUNE-ALERT-001"
_RUNBOOK_ESCALATE_CHRONIC = "RB-IPI-ESCALATE-CHRONIC-001"

_PATTERN_TO_RUNBOOK: Dict[PatternType, str] = {
    PatternType.CHRONIC_RECURRENCE: _RUNBOOK_ADD_AUTOMATION,
    PatternType.NO_RUNBOOK: _RUNBOOK_ADD_RUNBOOK,
    PatternType.ALERT_NOISE: _RUNBOOK_TUNE_ALERT,
    PatternType.MTTR_REGRESSION: _RUNBOOK_ESCALATE_CHRONIC,
    PatternType.SINGLE_POINT_FAILURE: _RUNBOOK_ESCALATE_CHRONIC,
}

_EXPECTED_OUTCOME: Dict[str, str] = {
    _RUNBOOK_ADD_AUTOMATION: "Automated remediation attached; chronic recurrence prevented.",
    _RUNBOOK_ADD_RUNBOOK: "Runbook linked to the recurring cluster; future MTTR reduced.",
    _RUNBOOK_TUNE_ALERT: "Alert thresholds tuned; low-value noise suppressed.",
    _RUNBOOK_ESCALATE_CHRONIC: "Escalated for engineering review; MTTR / SPOF risk reduced.",
}


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    patterns: List[IncidentPattern],
    settings: Settings,
    correlation_id: str,
) -> List[RunbookProposal]:
    """Return de-duplicated, per-class-capped propose-only runbook recommendations."""

    seen: set[tuple[str, str]] = set()
    per_class: Dict[str, int] = {}
    proposals: List[RunbookProposal] = []

    for pattern in patterns:
        runbook_id = _PATTERN_TO_RUNBOOK.get(pattern.pattern_type)
        if runbook_id is None:
            continue
        dedup_key = (pattern.target, runbook_id)
        if dedup_key in seen:
            continue
        if per_class.get(runbook_id, 0) >= settings.max_proposals_per_class:
            continue
        seen.add(dedup_key)
        per_class[runbook_id] = per_class.get(runbook_id, 0) + 1
        proposals.append(
            RunbookProposal(
                runbook_id=runbook_id,
                target=pattern.target,
                rationale=pattern.detail,
                expected_outcome=_EXPECTED_OUTCOME[runbook_id],
                confirmation_phrase=_phrase(runbook_id),
                execution_tool="runbooks_execute",
                correlation_id=correlation_id,
            )
        )

    proposals.sort(key=lambda proposal: (proposal.target, proposal.runbook_id))
    return proposals
