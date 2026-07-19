"""PROPOSE-ONLY runbook builders.

Counterparty & Credit Risk Intelligence never reduces an exposure, changes a
limit, re-rates a name, or closes a line. It PROPOSES gated runbooks:
  * RB-CPTY-REDUCE-EXPOSURE-001        — a credit line is at/over its limit.
  * RB-CPTY-REVIEW-LIMIT-001           — utilisation in the warning band.
  * RB-CPTY-REVIEW-DOWNGRADE-001       — a counterparty has been downgraded.
  * RB-CPTY-DIVERSIFY-CONCENTRATION-001 — portfolio concentration breached.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import (
    ConcentrationMetric,
    CounterpartyRisk,
    RunbookProposal,
)

RB_REDUCE_EXPOSURE = "RB-CPTY-REDUCE-EXPOSURE-001"
RB_REVIEW_LIMIT = "RB-CPTY-REVIEW-LIMIT-001"
RB_REVIEW_DOWNGRADE = "RB-CPTY-REVIEW-DOWNGRADE-001"
RB_DIVERSIFY = "RB-CPTY-DIVERSIFY-CONCENTRATION-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def _has(risk: CounterpartyRisk, signal: str) -> bool:
    return any(s.signal == signal for s in risk.signals)


def build_proposals(
    risks: List[CounterpartyRisk],
    concentration: ConcentrationMetric,
    settings: Settings,
    correlation_id: str,
    max_per_class: int = 50,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for r in risks[:max_per_class]:
        if _has(r, "limit-breach"):
            proposals.append(
                RunbookProposal(
                    runbookId=RB_REDUCE_EXPOSURE,
                    target=r.name,
                    rationale=r.rationale,
                    expectedOutcome=(
                        f"Reducing exposure to '{r.name}' back within its approved "
                        f"limit (utilisation {r.utilisation:.2f}) is proposed pending "
                        "human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_REDUCE_EXPOSURE),
                    correlationId=correlation_id,
                )
            )
        elif _has(r, "near-limit"):
            proposals.append(
                RunbookProposal(
                    runbookId=RB_REVIEW_LIMIT,
                    target=r.name,
                    rationale=r.rationale,
                    expectedOutcome=(
                        f"A limit review for '{r.name}' (utilisation "
                        f"{r.utilisation:.2f}) is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_REVIEW_LIMIT),
                    correlationId=correlation_id,
                )
            )

        if _has(r, "rating-downgrade"):
            proposals.append(
                RunbookProposal(
                    runbookId=RB_REVIEW_DOWNGRADE,
                    target=r.name,
                    rationale=r.rationale,
                    expectedOutcome=(
                        f"A credit review of '{r.name}' following its downgrade "
                        f"({r.prior_rating} -> {r.rating}) is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_REVIEW_DOWNGRADE),
                    correlationId=correlation_id,
                )
            )

    if (
        concentration.hhi_breach
        or concentration.single_name_breach
        or concentration.top_n_breach
    ):
        proposals.append(
            RunbookProposal(
                runbookId=RB_DIVERSIFY,
                target="portfolio",
                rationale=concentration.rationale,
                expectedOutcome=(
                    "A portfolio diversification review to bring concentration "
                    "(HHI / single-name / top-N) back within limits is proposed."
                ),
                confirmationPhrase=_phrase(RB_DIVERSIFY),
                correlationId=correlation_id,
            )
        )

    return proposals
