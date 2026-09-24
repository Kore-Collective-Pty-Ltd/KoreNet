"""PROPOSE-ONLY runbook builders.

SLO Intelligence never freezes a release, silences an alert, or mutates an SLO.
It PROPOSES gated runbooks:
  * RB-SLO-FREEZE-RELEASE-001     — error budget exhausted or fast-burn critical.
  * RB-SLO-BURN-ALERT-001         — burn-rate threshold exceeded (page/alert).
  * RB-SLO-ERRORBUDGET-REVIEW-001 — remaining budget below the review floor.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from decimal import Decimal
from typing import List

from .config import Settings
from .models import (
    BudgetForecast,
    BurnRate,
    ErrorBudgetStatus,
    RunbookProposal,
    Severity,
)

RB_FREEZE = "RB-SLO-FREEZE-RELEASE-001"
RB_BURN_ALERT = "RB-SLO-BURN-ALERT-001"
RB_BUDGET_REVIEW = "RB-SLO-ERRORBUDGET-REVIEW-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    error_budgets: List[ErrorBudgetStatus],
    burn_rates: List[BurnRate],
    forecasts: List[BudgetForecast],
    settings: Settings,
    correlation_id: str,
    max_per_class: int = 25,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    frozen: set[str] = set()
    freeze_threshold = Decimal(str(settings.freeze_burn_threshold))

    forecast_by_slo = {f.slo_name: f for f in forecasts}

    # 1. Exhausted or forecast-to-exhaust budgets -> propose a release freeze.
    for eb in error_budgets[:max_per_class]:
        fc = forecast_by_slo.get(eb.slo_name)
        will_exhaust = fc is not None and fc.exhaustion_within_window
        if (eb.exhausted or will_exhaust) and eb.slo_name not in frozen:
            frozen.add(eb.slo_name)
            reason = (
                "error budget is exhausted"
                if eb.exhausted
                else "error budget is forecast to exhaust before the window resets"
            )
            proposals.append(
                RunbookProposal(
                    runbookId=RB_FREEZE,
                    target=eb.slo_name,
                    rationale=(
                        f"SLO '{eb.slo_name}' ({eb.sli}) {reason}: consumed "
                        f"{eb.budget_consumed_fraction:.2%} of the {eb.window_days}d "
                        f"budget (objective {eb.objective})."
                    ),
                    expectedOutcome=(
                        f"A release freeze for '{eb.slo_name}' is proposed pending "
                        "human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_FREEZE),
                    correlationId=correlation_id,
                )
            )

    # 2. Fast/critical burn -> freeze; other threshold breaches -> alert.
    for br in burn_rates[:max_per_class]:
        if (
            br.burn_rate >= freeze_threshold or br.severity == Severity.CRITICAL
        ) and br.slo_name not in frozen:
            frozen.add(br.slo_name)
            proposals.append(
                RunbookProposal(
                    runbookId=RB_FREEZE,
                    target=br.slo_name,
                    rationale=(
                        f"SLO '{br.slo_name}' burn rate {br.burn_rate}x over the "
                        f"'{br.window}' window exceeds the freeze threshold "
                        f"{settings.freeze_burn_threshold}x."
                    ),
                    expectedOutcome=(
                        f"A release freeze for '{br.slo_name}' is proposed pending "
                        "human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_FREEZE),
                    correlationId=correlation_id,
                )
            )
        elif br.threshold_exceeded and br.slo_name not in frozen:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_BURN_ALERT,
                    target=br.slo_name,
                    rationale=(
                        f"SLO '{br.slo_name}' burn rate {br.burn_rate}x over the "
                        f"'{br.window}' window ({br.severity.value})."
                    ),
                    expectedOutcome=(
                        f"A burn-rate page/alert for '{br.slo_name}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_BURN_ALERT),
                    correlationId=correlation_id,
                )
            )

    # 3. Low remaining budget (not yet exhausted/frozen) -> propose a review.
    floor = Decimal(str(settings.budget_review_floor))
    for eb in error_budgets[:max_per_class]:
        if (
            not eb.exhausted
            and eb.slo_name not in frozen
            and eb.budget_remaining_fraction < floor
        ):
            proposals.append(
                RunbookProposal(
                    runbookId=RB_BUDGET_REVIEW,
                    target=eb.slo_name,
                    rationale=(
                        f"SLO '{eb.slo_name}' has only "
                        f"{eb.budget_remaining_fraction:.2%} of its error budget "
                        f"remaining (below the {settings.budget_review_floor:.0%} "
                        "review floor)."
                    ),
                    expectedOutcome=(
                        f"An error-budget review for '{eb.slo_name}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_BUDGET_REVIEW),
                    correlationId=correlation_id,
                )
            )

    return proposals
