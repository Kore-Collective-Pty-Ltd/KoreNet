"""PROPOSE-ONLY runbook builders for Fraud Pattern Intelligence.

SHADOW-MODE: this service blocks nothing, holds nothing, moves no money. It
PROPOSES gated runbooks a human fraud analyst must confirm via the runbook
executor:
  * RB-FRAUD-STEP-UP-AUTH-001         — velocity or ATO: challenge with step-up auth.
  * RB-FRAUD-HOLD-REVIEW-001          — BLOCK_REVIEW / amount anomaly: hold for review.
  * RB-FRAUD-BLOCK-DEVICE-REVIEW-001  — ATO: review blocking the unrecognised device.
  * RB-FRAUD-INVESTIGATE-VELOCITY-001 — velocity anomaly: open a velocity investigation.
"""

from __future__ import annotations

from typing import List, Set

from .models import RunbookProposal, SubjectFraud, SubjectStatus

RB_STEP_UP_AUTH = "RB-FRAUD-STEP-UP-AUTH-001"
RB_HOLD_REVIEW = "RB-FRAUD-HOLD-REVIEW-001"
RB_BLOCK_DEVICE_REVIEW = "RB-FRAUD-BLOCK-DEVICE-REVIEW-001"
RB_INVESTIGATE_VELOCITY = "RB-FRAUD-INVESTIGATE-VELOCITY-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    subjects: List[SubjectFraud],
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for s in subjects[:max_per_class]:
        sig: Set[str] = {h.signal for h in s.signals}
        target = f"account:{s.account}"

        if "velocity" in sig or "ato" in sig:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_STEP_UP_AUTH,
                    target=target,
                    rationale=s.rationale,
                    expectedOutcome=(
                        f"Challenging '{target}' with step-up authentication is "
                        "proposed pending human confirmation (no session is blocked)."
                    ),
                    confirmationPhrase=_phrase(RB_STEP_UP_AUTH),
                    correlationId=correlation_id,
                )
            )

        if s.status == SubjectStatus.BLOCK_REVIEW or "amount" in sig:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_HOLD_REVIEW,
                    target=target,
                    rationale=s.rationale,
                    expectedOutcome=(
                        f"Placing '{target}' transactions on a review hold is proposed "
                        "pending human confirmation (no funds are held by this service)."
                    ),
                    confirmationPhrase=_phrase(RB_HOLD_REVIEW),
                    correlationId=correlation_id,
                )
            )

        if "ato" in sig:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_BLOCK_DEVICE_REVIEW,
                    target=target,
                    rationale="Account-takeover pattern (new device + new beneficiary).",
                    expectedOutcome=(
                        f"Reviewing a block of the unrecognised device on '{target}' "
                        "is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_BLOCK_DEVICE_REVIEW),
                    correlationId=correlation_id,
                )
            )

        if "velocity" in sig:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_INVESTIGATE_VELOCITY,
                    target=target,
                    rationale="Velocity anomaly detected.",
                    expectedOutcome=(
                        f"Opening a velocity investigation on '{target}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_INVESTIGATE_VELOCITY),
                    correlationId=correlation_id,
                )
            )

    return proposals
