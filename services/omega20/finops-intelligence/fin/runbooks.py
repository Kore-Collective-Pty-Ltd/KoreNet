"""PROPOSE-ONLY runbook builders.

FIN never resizes, deallocates, or purchases. It PROPOSES gated runbooks:
  * RB-FINOPS-RIGHTSIZE-001         — downsize an under-utilized resource.
  * RB-FINOPS-DEALLOCATE-IDLE-001   — deallocate an idle resource.
  * RB-FINOPS-BUDGET-ALERT-001      — a budget is forecast to breach.
  * RB-FINOPS-COMMITMENT-PURCHASE-001 — commitment coverage below floor.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .models import (
    BudgetStatus,
    CommitmentGap,
    IdleResource,
    RightsizeAction,
    RightsizingRec,
    RunbookProposal,
)

RB_RIGHTSIZE = "RB-FINOPS-RIGHTSIZE-001"
RB_DEALLOCATE = "RB-FINOPS-DEALLOCATE-IDLE-001"
RB_BUDGET_ALERT = "RB-FINOPS-BUDGET-ALERT-001"
RB_COMMITMENT = "RB-FINOPS-COMMITMENT-PURCHASE-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    rightsizing: List[RightsizingRec],
    idle: List[IdleResource],
    budgets: List[BudgetStatus],
    commitment_gaps: List[CommitmentGap],
    correlation_id: str,
    max_per_class: int = 10,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for rec in rightsizing[:max_per_class]:
        if rec.action == RightsizeAction.DEALLOCATE:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_DEALLOCATE,
                    target=rec.resource_id,
                    rationale=rec.rationale,
                    expectedOutcome=(
                        f"Deallocation of '{rec.resource_id}' is proposed "
                        f"(~${rec.est_monthly_saving}/mo) pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_DEALLOCATE),
                    correlationId=correlation_id,
                )
            )
        elif rec.action == RightsizeAction.DOWNSIZE:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_RIGHTSIZE,
                    target=rec.resource_id,
                    rationale=rec.rationale,
                    expectedOutcome=(
                        f"A downsize of '{rec.resource_id}' is proposed "
                        f"(~${rec.est_monthly_saving}/mo) pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_RIGHTSIZE),
                    correlationId=correlation_id,
                )
            )

    for b in budgets:
        if b.breach_forecast:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_BUDGET_ALERT,
                    target=b.scope,
                    rationale=(
                        f"Budget '{b.scope}' forecast ${b.forecast_end_of_month} "
                        f"exceeds limit ${b.limit} (utilization {b.utilization:.0%})."
                    ),
                    expectedOutcome=(
                        f"A budget-breach alert/escalation for '{b.scope}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_BUDGET_ALERT),
                    correlationId=correlation_id,
                )
            )

    for g in commitment_gaps[:max_per_class]:
        proposals.append(
            RunbookProposal(
                runbookId=RB_COMMITMENT,
                target=g.scope,
                rationale=(
                    f"Commitment coverage {g.coverage:.0%} below floor with "
                    f"${g.on_demand_spend}/mo on-demand spend."
                ),
                expectedOutcome=(
                    f"A reservation/savings-plan purchase of ~${g.recommended_commitment} "
                    f"for '{g.scope}' is proposed pending human confirmation."
                ),
                confirmationPhrase=_phrase(RB_COMMITMENT),
                correlationId=correlation_id,
            )
        )

    return proposals
