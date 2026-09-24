"""PROPOSE-ONLY runbook builders for Market Abuse Surveillance Intelligence.

SHADOW-MODE: this service halts nothing, cancels no order, and files nothing. It
PROPOSES gated runbooks a human market-surveillance analyst must confirm via the
runbook executor:
  * RB-SURV-ESCALATE-ALERT-001        - ALERT participant: escalate to a surveillance analyst.
  * RB-SURV-ENHANCED-WATCH-001        - MONITOR participant: place under enhanced watch.
  * RB-SURV-PROPOSE-STOR-001          - severe (wash, or spoofing+layering): draft a STOR for review.
  * RB-SURV-INVESTIGATE-CROSS-ACCOUNT-001 - wash / linked-account signal: open a cross-account investigation.
A finding never halts trading, cancels orders, or files a report - humans decide.
"""

from __future__ import annotations

from typing import List, Set

from .models import ParticipantAlert, ParticipantStatus, RunbookProposal

RB_ESCALATE = "RB-SURV-ESCALATE-ALERT-001"
RB_ENHANCED_WATCH = "RB-SURV-ENHANCED-WATCH-001"
RB_PROPOSE_STOR = "RB-SURV-PROPOSE-STOR-001"
RB_INVESTIGATE_CROSS = "RB-SURV-INVESTIGATE-CROSS-ACCOUNT-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    participants: List[ParticipantAlert],
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for p in participants[:max_per_class]:
        pat: Set[str] = {h.pattern for h in p.patterns}
        target = f"account:{p.account}"

        if p.status == ParticipantStatus.ALERT:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_ESCALATE,
                    target=target,
                    rationale=p.rationale,
                    expectedOutcome=(
                        f"Escalating '{target}' to a market-surveillance analyst for "
                        "review is proposed (no trading halt or cancellation occurs "
                        "without human confirmation)."
                    ),
                    confirmationPhrase=_phrase(RB_ESCALATE),
                    correlationId=correlation_id,
                )
            )
        elif p.status == ParticipantStatus.MONITOR:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_ENHANCED_WATCH,
                    target=target,
                    rationale=p.rationale,
                    expectedOutcome=(
                        f"Placing '{target}' under enhanced order-flow watch is "
                        "proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_ENHANCED_WATCH),
                    correlationId=correlation_id,
                )
            )

        if "wash-trade" in pat:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_INVESTIGATE_CROSS,
                    target=target,
                    rationale="Self-cross / linked-account wash-trade signal detected.",
                    expectedOutcome=(
                        f"Opening a cross-account (linked-account) investigation around "
                        f"'{target}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_INVESTIGATE_CROSS),
                    correlationId=correlation_id,
                )
            )

        severe = ("wash-trade" in pat) or ({"spoofing", "layering"}.issubset(pat))
        if p.status == ParticipantStatus.ALERT and severe:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_PROPOSE_STOR,
                    target=target,
                    rationale=(
                        "Severe combined market-abuse patterns ("
                        + ", ".join(sorted(pat))
                        + "); draft a Suspicious Transaction & Order Report for review."
                    ),
                    expectedOutcome=(
                        f"Drafting a STOR for '{target}' for compliance review is "
                        "proposed (no filing occurs without human confirmation)."
                    ),
                    confirmationPhrase=_phrase(RB_PROPOSE_STOR),
                    correlationId=correlation_id,
                )
            )

    return proposals
