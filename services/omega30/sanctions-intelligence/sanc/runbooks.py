"""Propose-only remediation runbooks for sanctions screening findings.

This service NEVER executes a runbook. It emits proposals whose confirmation
phrase must be typed by a human operator and handed to the gated
``runbooks_execute`` tool. Nothing here moves money or blocks a party.
"""

from __future__ import annotations

from typing import Dict, List

from .config import Settings
from .models import ListFreshness, RunbookProposal, SubjectScreen

RB_ESCALATE_TRUE_MATCH = "RB-SANC-ESCALATE-TRUE-MATCH-001"
RB_REFRESH_WATCHLIST = "RB-SANC-REFRESH-WATCHLIST-001"
RB_TUNE_FUZZY_THRESHOLD = "RB-SANC-TUNE-FUZZY-THRESHOLD-001"
RB_CLEAR_FALSE_POSITIVE = "RB-SANC-CLEAR-FALSE-POSITIVE-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def _proposal(
    runbook_id: str,
    target: str,
    rationale: str,
    expected_outcome: str,
    correlation_id: str,
) -> RunbookProposal:
    return RunbookProposal(
        runbook_id=runbook_id,
        target=target,
        rationale=rationale,
        expected_outcome=expected_outcome,
        confirmation_phrase=_phrase(runbook_id),
        correlation_id=correlation_id,
    )


def build_proposals(
    screens: List[SubjectScreen],
    freshness: List[ListFreshness],
    correlation_id: str,
    settings: Settings,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    """Derive propose-only runbooks from screens and list freshness."""

    match_t = settings.match_threshold
    review = settings.review_threshold
    proposals: List[RunbookProposal] = []
    counts: Dict[str, int] = {
        RB_ESCALATE_TRUE_MATCH: 0,
        RB_TUNE_FUZZY_THRESHOLD: 0,
        RB_CLEAR_FALSE_POSITIVE: 0,
        RB_REFRESH_WATCHLIST: 0,
    }

    for screen in screens:
        effective = [m for m in screen.matches if not m.disambiguated]
        true_matches = [
            m for m in effective if m.on_active_list and m.score >= match_t
        ]
        review_matches = [m for m in effective if review <= m.score < match_t]
        false_positives = [m for m in screen.matches if m.disambiguated]

        if true_matches and counts[RB_ESCALATE_TRUE_MATCH] < max_per_class:
            top = true_matches[0]
            proposals.append(
                _proposal(
                    RB_ESCALATE_TRUE_MATCH,
                    screen.subject_id,
                    (
                        f"Subject '{screen.name}' matches active "
                        f"{top.list_source} entry {top.entry_id} "
                        f"('{top.matched_name}') at score {top.score} "
                        f"({top.match_tier})."
                    ),
                    "Compliance officer confirms the true match and escalates "
                    "the subject for enhanced due diligence.",
                    correlation_id,
                )
            )
            counts[RB_ESCALATE_TRUE_MATCH] += 1

        if (
            review_matches
            and not true_matches
            and counts[RB_TUNE_FUZZY_THRESHOLD] < max_per_class
        ):
            top = review_matches[0]
            proposals.append(
                _proposal(
                    RB_TUNE_FUZZY_THRESHOLD,
                    screen.subject_id,
                    (
                        f"Subject '{screen.name}' sits in the review band with "
                        f"score {top.score} against {top.list_source} entry "
                        f"{top.entry_id}; threshold tuning may resolve the "
                        f"borderline candidate."
                    ),
                    "Analyst reviews the fuzzy-match threshold and confirms or "
                    "adjusts the review band for this pattern.",
                    correlation_id,
                )
            )
            counts[RB_TUNE_FUZZY_THRESHOLD] += 1

        for fp in false_positives:
            if counts[RB_CLEAR_FALSE_POSITIVE] >= max_per_class:
                break
            proposals.append(
                _proposal(
                    RB_CLEAR_FALSE_POSITIVE,
                    f"{screen.subject_id}#{fp.entry_id}",
                    (
                        f"Name hit against {fp.list_source} entry {fp.entry_id} "
                        f"downgraded by disambiguation ({fp.disambiguation_reason}); "
                        f"candidate for false-positive clearance."
                    ),
                    "Analyst confirms the disambiguation and records the "
                    "cleared false positive for audit.",
                    correlation_id,
                )
            )
            counts[RB_CLEAR_FALSE_POSITIVE] += 1

    for entry in freshness:
        if entry.stale and counts[RB_REFRESH_WATCHLIST] < max_per_class:
            proposals.append(
                _proposal(
                    RB_REFRESH_WATCHLIST,
                    entry.list_source,
                    (
                        f"Watchlist '{entry.list_source}' last refreshed "
                        f"{entry.newest_hours}h ago, beyond the "
                        f"{settings.list_freshness_sla_hours}h SLA."
                    ),
                    "Data engineer re-ingests the watchlist source and confirms "
                    "freshness returns within SLA.",
                    correlation_id,
                )
            )
            counts[RB_REFRESH_WATCHLIST] += 1

    return proposals
