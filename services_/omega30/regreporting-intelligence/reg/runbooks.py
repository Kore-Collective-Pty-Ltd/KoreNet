"""PROPOSE-ONLY runbook builders for Regulatory Reporting Intelligence.

SHADOW-MODE: this service submits nothing and files nothing. It PROPOSES gated
runbooks a human reporting officer must confirm via the runbook executor:
  * RB-REG-PROPOSE-FILING-001      — ALERT obligation: draft the outstanding filing for review.
  * RB-REG-COMPLETENESS-REVIEW-001 — MONITOR obligation: open a completeness review.
  * RB-REG-LATE-SUBMISSION-001     — late-submission pattern: open a timeliness remediation.
  * RB-REG-COVERAGE-GAP-001        — severe (submission-gap or coverage-gap) & ALERT: escalate a coverage-gap DECISION.
A finding never triggers a submission, filing, or freeze — humans decide.
"""

from __future__ import annotations

from typing import List, Set

from .models import ObligationAlert, ObligationStatus, RunbookProposal

RB_PROPOSE_FILING = "RB-REG-PROPOSE-FILING-001"
RB_COMPLETENESS_REVIEW = "RB-REG-COMPLETENESS-REVIEW-001"
RB_LATE_SUBMISSION = "RB-REG-LATE-SUBMISSION-001"
RB_COVERAGE_GAP = "RB-REG-COVERAGE-GAP-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    obligations: List[ObligationAlert],
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for o in obligations[:max_per_class]:
        finds: Set[str] = {f.finding for f in o.findings}
        target = f"obligation:{o.obligation}"

        if o.status == ObligationStatus.ALERT:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_PROPOSE_FILING,
                    target=target,
                    rationale=o.rationale,
                    expectedOutcome=(
                        f"Drafting the outstanding regulatory filing for '{target}' "
                        "for reporting-officer review is proposed (no submission "
                        "occurs without human confirmation)."
                    ),
                    confirmationPhrase=_phrase(RB_PROPOSE_FILING),
                    correlationId=correlation_id,
                )
            )
        elif o.status == ObligationStatus.MONITOR:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_COMPLETENESS_REVIEW,
                    target=target,
                    rationale=o.rationale,
                    expectedOutcome=(
                        f"Opening a report-completeness review for '{target}' is "
                        "proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_COMPLETENESS_REVIEW),
                    correlationId=correlation_id,
                )
            )

        if "late-submission" in finds:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_LATE_SUBMISSION,
                    target=target,
                    rationale="Late-submission pattern detected.",
                    expectedOutcome=(
                        f"Opening a submission-timeliness remediation for '{target}' "
                        "is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_LATE_SUBMISSION),
                    correlationId=correlation_id,
                )
            )

        severe = ("submission-gap" in finds) or ("coverage-gap" in finds)
        if o.status == ObligationStatus.ALERT and severe:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_COVERAGE_GAP,
                    target=target,
                    rationale=(
                        "Severe reporting gap ("
                        + ", ".join(sorted(finds))
                        + "); escalate for a human coverage-gap decision."
                    ),
                    expectedOutcome=(
                        f"Escalating '{target}' for a human coverage-gap DECISION is "
                        "proposed (no filing is submitted by this service)."
                    ),
                    confirmationPhrase=_phrase(RB_COVERAGE_GAP),
                    correlationId=correlation_id,
                )
            )

    return proposals
