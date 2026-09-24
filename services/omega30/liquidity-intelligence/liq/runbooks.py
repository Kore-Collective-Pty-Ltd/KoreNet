"""PROPOSE-ONLY runbook recommendations.

This service NEVER executes state-changing operations. It proposes runbooks and
returns the exact confirmation phrase a human treasury operator must supply to
the governed runbook-executor. Raising HQLA, adding term funding, and adjusting
intraday buffers happen only through that executor after the confirmation phrase
+ PNR preflight pass. Moves no money.
"""

from __future__ import annotations

from typing import List

from .models import PositionAssessment, RunbookProposal

RB_RAISE_HQLA = "RB-LIQ-RAISE-HQLA-001"
RB_TERM_FUNDING = "RB-LIQ-TERM-FUNDING-001"
RB_INTRADAY_BUFFER = "RB-LIQ-INTRADAY-BUFFER-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def propose(
    assessments: List[PositionAssessment], correlation_id: str
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    for a in assessments:
        sig_names = {s.signal for s in a.signals}
        target = f"{a.entity}/{a.currency}"

        if {"LCR_BREACH", "LCR_AT_RISK"} & sig_names:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_RAISE_HQLA,
                    target=target,
                    rationale=(
                        f"{target} LCR {a.lcr} below tolerance; raise HQLA or reduce "
                        "30-day net outflows to restore the coverage ratio."
                    ),
                    expectedOutcome="HQLA top-up / outflow-reduction plan opened for treasury.",
                    confirmationPhrase=_phrase(RB_RAISE_HQLA),
                    correlationId=correlation_id,
                )
            )
        if ({"NSFR_BREACH", "NSFR_AT_RISK"} & sig_names) or a.funding_gap > 0:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_TERM_FUNDING,
                    target=target,
                    rationale=(
                        f"{target} NSFR {a.nsfr} / funding gap {a.funding_gap}; add "
                        "stable/term funding to close the structural gap."
                    ),
                    expectedOutcome="Term / stable-funding sourcing plan opened for treasury.",
                    confirmationPhrase=_phrase(RB_TERM_FUNDING),
                    correlationId=correlation_id,
                )
            )
        if {"INTRADAY_BREACH", "INTRADAY_AT_RISK"} & sig_names:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_INTRADAY_BUFFER,
                    target=target,
                    rationale=(
                        f"{target} intraday utilisation {a.intraday_utilisation}; "
                        "increase the intraday buffer or reprioritise the payment queue."
                    ),
                    expectedOutcome="Intraday-buffer adjustment / queue-reprioritisation plan opened.",
                    confirmationPhrase=_phrase(RB_INTRADAY_BUFFER),
                    correlationId=correlation_id,
                )
            )
    return proposals
