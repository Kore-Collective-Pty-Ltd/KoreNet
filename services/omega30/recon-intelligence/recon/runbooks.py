"""PROPOSE-ONLY runbook builders for Settlement Reconciliation Intelligence.

SHADOW-MODE: this service posts no correcting entry and moves no money. It
PROPOSES gated runbooks a human operations officer must confirm:
  * RB-RECON-INVESTIGATE-BREAK-001 — a material amount/date break.
  * RB-RECON-CHASE-UNMATCHED-001   — an unmatched item not yet stale.
  * RB-RECON-ESCALATE-STALE-001    — an unmatched item past the critical age.
  * RB-RECON-WRITE-OFF-REVIEW-001  — an immaterial amount break (write-off review).
"""

from __future__ import annotations

from typing import List

from .models import AccountRecon, RunbookProposal

RB_INVESTIGATE_BREAK = "RB-RECON-INVESTIGATE-BREAK-001"
RB_CHASE_UNMATCHED = "RB-RECON-CHASE-UNMATCHED-001"
RB_ESCALATE_STALE = "RB-RECON-ESCALATE-STALE-001"
RB_WRITE_OFF_REVIEW = "RB-RECON-WRITE-OFF-REVIEW-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    accounts: List[AccountRecon],
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for a in accounts[:max_per_class]:
        base = f"{a.kind}:{a.account}"

        for b in a.breaks:
            target = f"{base}#{b.reference}"
            if b.material or b.kind == "date":
                proposals.append(
                    RunbookProposal(
                        runbookId=RB_INVESTIGATE_BREAK,
                        target=target,
                        rationale=(
                            f"{b.kind} break on {b.reference}: ours={b.our_value} "
                            f"theirs={b.their_value} (delta {b.delta})."
                        ),
                        expectedOutcome=(
                            f"Investigating the {b.kind} break on '{target}' is "
                            "proposed pending human confirmation."
                        ),
                        confirmationPhrase=_phrase(RB_INVESTIGATE_BREAK),
                        correlationId=correlation_id,
                    )
                )
            else:
                proposals.append(
                    RunbookProposal(
                        runbookId=RB_WRITE_OFF_REVIEW,
                        target=target,
                        rationale=(
                            f"Immaterial amount break on {b.reference} "
                            f"(delta {b.delta}); below the materiality threshold."
                        ),
                        expectedOutcome=(
                            f"A write-off REVIEW of the immaterial break on '{target}' "
                            "is proposed (no write-off is posted by this service)."
                        ),
                        confirmationPhrase=_phrase(RB_WRITE_OFF_REVIEW),
                        correlationId=correlation_id,
                    )
                )

        for u in a.unmatched:
            target = f"{base}#{u.reference}"
            if u.critical:
                proposals.append(
                    RunbookProposal(
                        runbookId=RB_ESCALATE_STALE,
                        target=target,
                        rationale=(
                            f"Unmatched {u.side} item {u.reference} aged {u.age_days}d "
                            "(past the critical threshold)."
                        ),
                        expectedOutcome=(
                            f"Escalating stale unmatched item '{target}' is proposed."
                        ),
                        confirmationPhrase=_phrase(RB_ESCALATE_STALE),
                        correlationId=correlation_id,
                    )
                )
            else:
                proposals.append(
                    RunbookProposal(
                        runbookId=RB_CHASE_UNMATCHED,
                        target=target,
                        rationale=(
                            f"Unmatched {u.side} item {u.reference} aged {u.age_days}d."
                        ),
                        expectedOutcome=(
                            f"Chasing/confirming unmatched item '{target}' with the "
                            "counterparty bank is proposed."
                        ),
                        confirmationPhrase=_phrase(RB_CHASE_UNMATCHED),
                        correlationId=correlation_id,
                    )
                )

    return proposals
