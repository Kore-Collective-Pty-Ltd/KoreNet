"""PROPOSE-ONLY runbook builders for Sanctions & Watchlist Screening Intelligence.

SHADOW-MODE: this service blocks nothing, holds nothing, freezes nothing, rejects
no payment, and files nothing. It PROPOSES gated runbooks a human compliance
officer must confirm via the runbook executor:

  * RB-SANC-PROPOSE-ESCALATE-HIT-001 — HIT party: escalate a confirmed match for
                                       a compliance-officer decision.
  * RB-SANC-REVIEW-POTENTIAL-001     — REVIEW party: queue a potential match for
                                       analyst adjudication.
  * RB-SANC-CLEAR-FALSE-POSITIVE-001 — potential match: propose clearing it as a
                                       false positive pending human confirmation.
  * RB-SANC-FILE-SAR-REVIEW-001      — HIT against a high-severity list (OFAC/UN):
                                       escalate for a human regulatory-filing DECISION.

A finding never blocks, holds, freezes, or rejects a payment and never files a
report — humans decide, and the runbook executor independently enforces the
confirmation phrase plus the PNR preflight gate.
"""

from __future__ import annotations

from typing import List, Set

from .models import (
    MatchClass,
    PartyAlert,
    PartyStatus,
    RunbookProposal,
    WatchlistSource,
)

RB_PROPOSE_ESCALATE_HIT = "RB-SANC-PROPOSE-ESCALATE-HIT-001"
RB_REVIEW_POTENTIAL = "RB-SANC-REVIEW-POTENTIAL-001"
RB_CLEAR_FALSE_POSITIVE = "RB-SANC-CLEAR-FALSE-POSITIVE-001"
RB_FILE_SAR_REVIEW = "RB-SANC-FILE-SAR-REVIEW-001"

_HIGH_SEVERITY_SOURCES = {WatchlistSource.OFAC, WatchlistSource.UN}


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    parties: List[PartyAlert],
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for p in parties[:max_per_class]:
        classes: Set[MatchClass] = {m.match_class for m in p.matches}
        target = f"party:{p.party}"

        if p.status == PartyStatus.HIT:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_PROPOSE_ESCALATE_HIT,
                    target=target,
                    rationale=p.rationale,
                    expectedOutcome=(
                        f"Escalating '{target}' as a confirmed watchlist match for a "
                        "compliance-officer decision is proposed. No payment is "
                        "blocked, held, frozen, or rejected without human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_PROPOSE_ESCALATE_HIT),
                    correlationId=correlation_id,
                )
            )
        elif p.status == PartyStatus.REVIEW:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_REVIEW_POTENTIAL,
                    target=target,
                    rationale=p.rationale,
                    expectedOutcome=(
                        f"Queuing '{target}' for analyst adjudication of a potential "
                        "watchlist match is proposed. Nothing is blocked or frozen."
                    ),
                    confirmationPhrase=_phrase(RB_REVIEW_POTENTIAL),
                    correlationId=correlation_id,
                )
            )

        if MatchClass.POTENTIAL in classes:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_CLEAR_FALSE_POSITIVE,
                    target=target,
                    rationale="Potential (non-confirmed) match present.",
                    expectedOutcome=(
                        f"Proposing that an analyst clear '{target}' as a false "
                        "positive (whitelist decision) pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_CLEAR_FALSE_POSITIVE),
                    correlationId=correlation_id,
                )
            )

        high_severity_true = any(
            m.match_class == MatchClass.TRUE and m.source in _HIGH_SEVERITY_SOURCES
            for m in p.matches
        )
        if p.status == PartyStatus.HIT and high_severity_true:
            sources = sorted(
                {
                    m.source.value.upper()
                    for m in p.matches
                    if m.match_class == MatchClass.TRUE
                    and m.source in _HIGH_SEVERITY_SOURCES
                }
            )
            proposals.append(
                RunbookProposal(
                    runbookId=RB_FILE_SAR_REVIEW,
                    target=target,
                    rationale=(
                        "Confirmed match against a high-severity list ("
                        + ", ".join(sources)
                        + "); escalate for a human regulatory-filing decision."
                    ),
                    expectedOutcome=(
                        f"Escalating '{target}' for a human regulatory-filing DECISION "
                        "is proposed (no report is filed by this service)."
                    ),
                    confirmationPhrase=_phrase(RB_FILE_SAR_REVIEW),
                    correlationId=correlation_id,
                )
            )

    return proposals
