"""PROPOSE-ONLY runbook builders for Liquidity Risk Intelligence.

SHADOW-MODE: this service moves no funds, reserves no liquidity and executes no
transfer. It PROPOSES gated runbooks a human treasury/liquidity officer must
confirm via the runbook executor:
  * RB-LIQ-PREFUND-001            — ALERT bucket: propose a prefunding action for review.
  * RB-LIQ-BUFFER-REVIEW-001      — MONITOR bucket: open a buffer review.
  * RB-LIQ-INTRADAY-SMOOTHING-001 — buffer-breach forecast: propose intraday-flow smoothing.
  * RB-LIQ-FUNDING-GAP-001        — severe (funding-gap or lcr-breach) & ALERT: escalate a funding-gap DECISION.
A finding never triggers a transfer, prefunding or reservation — humans decide.
"""

from __future__ import annotations

from typing import List, Set

from .models import BucketStatus, CurrencyAlert, RunbookProposal

RB_PREFUND = "RB-LIQ-PREFUND-001"
RB_BUFFER_REVIEW = "RB-LIQ-BUFFER-REVIEW-001"
RB_INTRADAY_SMOOTHING = "RB-LIQ-INTRADAY-SMOOTHING-001"
RB_FUNDING_GAP = "RB-LIQ-FUNDING-GAP-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    buckets: List[CurrencyAlert],
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for b in buckets[:max_per_class]:
        finds: Set[str] = {f.finding for f in b.findings}
        target = f"currency:{b.currency}"

        if b.status == BucketStatus.ALERT:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_PREFUND,
                    target=target,
                    rationale=b.rationale,
                    expectedOutcome=(
                        f"Proposing a prefunding action for '{target}' for "
                        "treasury-officer review (no funds move without human "
                        "confirmation)."
                    ),
                    confirmationPhrase=_phrase(RB_PREFUND),
                    correlationId=correlation_id,
                )
            )
        elif b.status == BucketStatus.MONITOR:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_BUFFER_REVIEW,
                    target=target,
                    rationale=b.rationale,
                    expectedOutcome=(
                        f"Opening a liquidity-buffer review for '{target}' is "
                        "proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_BUFFER_REVIEW),
                    correlationId=correlation_id,
                )
            )

        if "buffer-breach" in finds:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_INTRADAY_SMOOTHING,
                    target=target,
                    rationale="Projected buffer-breach forecast detected.",
                    expectedOutcome=(
                        f"Proposing intraday-flow smoothing for '{target}' to "
                        "protect the minimum buffer."
                    ),
                    confirmationPhrase=_phrase(RB_INTRADAY_SMOOTHING),
                    correlationId=correlation_id,
                )
            )

        severe = ("funding-gap" in finds) or ("lcr-breach" in finds)
        if b.status == BucketStatus.ALERT and severe:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_FUNDING_GAP,
                    target=target,
                    rationale=(
                        "Severe liquidity shortfall ("
                        + ", ".join(sorted(finds))
                        + "); escalate for a human funding-gap decision."
                    ),
                    expectedOutcome=(
                        f"Escalating '{target}' for a human funding-gap DECISION is "
                        "proposed (no funds are moved by this service)."
                    ),
                    confirmationPhrase=_phrase(RB_FUNDING_GAP),
                    correlationId=correlation_id,
                )
            )

    return proposals
