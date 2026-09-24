"""PROPOSE-ONLY runbook builders for AML / Transaction Monitoring Intelligence.

SHADOW-MODE: this service files nothing and freezes nothing. It PROPOSES gated
runbooks a human compliance officer must confirm via the runbook executor:
  * RB-AML-PROPOSE-SAR-001         — ALERT subject: draft a SAR for review.
  * RB-AML-ENHANCED-MONITORING-001 — MONITOR subject: place under enhanced monitoring.
  * RB-AML-FREEZE-REVIEW-001       — severe (structuring+layering or mule): escalate for a freeze DECISION.
  * RB-AML-INVESTIGATE-NETWORK-001 — mule-network signal: open a network investigation.
A finding never triggers a freeze, block, or filing — humans decide.
"""

from __future__ import annotations

from typing import List, Set

from .models import RunbookProposal, SubjectAlert, SubjectStatus

RB_PROPOSE_SAR = "RB-AML-PROPOSE-SAR-001"
RB_ENHANCED_MONITORING = "RB-AML-ENHANCED-MONITORING-001"
RB_FREEZE_REVIEW = "RB-AML-FREEZE-REVIEW-001"
RB_INVESTIGATE_NETWORK = "RB-AML-INVESTIGATE-NETWORK-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    subjects: List[SubjectAlert],
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for s in subjects[:max_per_class]:
        typ: Set[str] = {t.typology for t in s.typologies}
        target = f"account:{s.account}"

        if s.status == SubjectStatus.ALERT:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_PROPOSE_SAR,
                    target=target,
                    rationale=s.rationale,
                    expectedOutcome=(
                        f"Drafting a Suspicious Activity Report for '{target}' for "
                        "compliance-officer review is proposed (no filing occurs "
                        "without human confirmation)."
                    ),
                    confirmationPhrase=_phrase(RB_PROPOSE_SAR),
                    correlationId=correlation_id,
                )
            )
        elif s.status == SubjectStatus.MONITOR:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_ENHANCED_MONITORING,
                    target=target,
                    rationale=s.rationale,
                    expectedOutcome=(
                        f"Placing '{target}' under enhanced transaction monitoring "
                        "is proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_ENHANCED_MONITORING),
                    correlationId=correlation_id,
                )
            )

        if "mule-network" in typ:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_INVESTIGATE_NETWORK,
                    target=target,
                    rationale="Mule-network links detected.",
                    expectedOutcome=(
                        f"Opening a mule-network investigation around '{target}' is "
                        "proposed."
                    ),
                    confirmationPhrase=_phrase(RB_INVESTIGATE_NETWORK),
                    correlationId=correlation_id,
                )
            )

        severe = ({"structuring", "layering"}.issubset(typ)) or ("mule-network" in typ)
        if s.status == SubjectStatus.ALERT and severe:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_FREEZE_REVIEW,
                    target=target,
                    rationale=(
                        "Severe combined typologies ("
                        + ", ".join(sorted(typ))
                        + "); escalate for a human freeze decision."
                    ),
                    expectedOutcome=(
                        f"Escalating '{target}' for a human account-freeze DECISION "
                        "is proposed (no freeze is applied by this service)."
                    ),
                    confirmationPhrase=_phrase(RB_FREEZE_REVIEW),
                    correlationId=correlation_id,
                )
            )

    return proposals
