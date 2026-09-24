"""PROPOSE-ONLY runbook proposals for Churn & Retention Intelligence.

The service posts nothing and sends no offers, re-engagement or escalations. Each
proposal names a gated runbook a human retention/operations officer may confirm
via the runbook executor (which additionally enforces the PNR preflight gate). It
carries the exact confirmation phrase; execution happens out of band.
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import CohortDrift, CustomerChurnRisk, RunbookProposal

RB_CHURN_SAVE_OFFER = "RB-CHURN-SAVE-OFFER-001"
RB_CHURN_REENGAGE_DORMANT = "RB-CHURN-REENGAGE-DORMANT-001"
RB_CHURN_COHORT_REVIEW = "RB-CHURN-COHORT-REVIEW-001"
RB_CHURN_ESCALATE_VIP = "RB-CHURN-ESCALATE-VIP-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    customers: List[CustomerChurnRisk],
    cohorts: List[CohortDrift],
    settings: Settings,
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    """Derive PROPOSE-ONLY runbook proposals from scored customers and cohorts."""
    proposals: List[RunbookProposal] = []
    counts = {
        RB_CHURN_SAVE_OFFER: 0,
        RB_CHURN_REENGAGE_DORMANT: 0,
        RB_CHURN_COHORT_REVIEW: 0,
        RB_CHURN_ESCALATE_VIP: 0,
    }

    def _add(runbook_id: str, target: str, rationale: str, outcome: str) -> None:
        if counts[runbook_id] >= max_per_class:
            return
        counts[runbook_id] += 1
        proposals.append(
            RunbookProposal(
                runbookId=runbook_id,
                target=target,
                rationale=rationale,
                expectedOutcome=outcome,
                confirmationPhrase=_phrase(runbook_id),
                executionTool="runbooks_execute",
                correlationId=correlation_id,
            )
        )

    for c in customers:
        churn_high = c.churn_risk >= settings.risk_ceiling
        # High churn risk -> propose a targeted save offer.
        if churn_high:
            _add(
                RB_CHURN_SAVE_OFFER,
                c.customer_id,
                (
                    f"customer {c.customer_id} churn risk {c.churn_risk} at/over "
                    f"ceiling {settings.risk_ceiling}"
                ),
                "extend a targeted retention/save offer to this customer",
            )
        # Dormant -> propose a re-engagement campaign.
        if c.dormancy_breach:
            _add(
                RB_CHURN_REENGAGE_DORMANT,
                c.customer_id,
                (
                    f"customer {c.customer_id} dormant "
                    f"{c.days_since_last_activity}d over baseline "
                    f"{c.dormancy_threshold_days}d"
                ),
                "launch a re-engagement campaign for this dormant customer",
            )
        # VIP at risk (high churn or dormant) -> escalate to a relationship owner.
        if c.is_vip and (churn_high or c.dormancy_breach):
            _add(
                RB_CHURN_ESCALATE_VIP,
                c.customer_id,
                (
                    f"VIP customer {c.customer_id} (value {c.monetary_value}) at "
                    f"risk (churn {c.churn_risk}, status {c.status.value})"
                ),
                "escalate this VIP to a relationship owner for hands-on retention",
            )

    for d in cohorts:
        # Cohort retention drift over ceiling -> propose a cohort review.
        if d.drift_breach:
            _add(
                RB_CHURN_COHORT_REVIEW,
                d.cohort_id,
                (
                    f"cohort {d.cohort_id} retention drift {d.retention_drift} over "
                    f"ceiling {settings.retention_drift_ceiling}"
                ),
                "review the cohort retention decay and remediation options",
            )

    return proposals
