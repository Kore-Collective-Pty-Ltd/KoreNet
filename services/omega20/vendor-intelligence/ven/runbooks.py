"""PROPOSE-ONLY runbook builders for Licensing & Vendor Spend Intelligence.

This vertical never rightsizes a license, reconciles a contract, consolidates
vendors, or triggers a renewal. It PROPOSES gated runbooks:
  * RB-VEN-RIGHTSIZE-LICENSE-001  — license failing (over-provisioned / wasteful).
  * RB-VEN-CONTRACT-RECONCILE-001 — entitlement contract risk detected.
  * RB-VEN-CONSOLIDATE-001        — seat count badly misaligned with need.
  * RB-VEN-RENEWAL-REVIEW-001     — imminent renewal or wasted spend.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .models import (
    DimensionStatus,
    LicenseAssessment,
    LicenseStatus,
    RunbookProposal,
)

RB_RIGHTSIZE = "RB-VEN-RIGHTSIZE-LICENSE-001"
RB_CONTRACT_RECONCILE = "RB-VEN-CONTRACT-RECONCILE-001"
RB_CONSOLIDATE = "RB-VEN-CONSOLIDATE-001"
RB_RENEWAL_REVIEW = "RB-VEN-RENEWAL-REVIEW-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    licenses: List[LicenseAssessment],
    correlation_id: str,
    max_per_class: int = 50,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for a in licenses[:max_per_class]:
        target = f"{a.vendor}/{a.name}"

        if a.status == LicenseStatus.FAILING:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_RIGHTSIZE,
                    target=target,
                    rationale=(
                        f"License score {a.license_score} with "
                        f"{a.utilisation.status.value} utilisation and "
                        f"{a.spend.status.value} spend; license is failing."
                    ),
                    expectedOutcome=(
                        f"Rightsizing the '{target}' license (seat/tier reduction) "
                        "is proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_RIGHTSIZE),
                    correlationId=correlation_id,
                )
            )

        if a.contract_risk.has_risk:
            detail = []
            if a.contract_risk.missing_required:
                detail.append(
                    "missing required: " + ", ".join(a.contract_risk.missing_required)
                )
            if a.contract_risk.tier_changed:
                detail.append(
                    "tier changed: " + ", ".join(a.contract_risk.tier_changed)
                )
            if a.contract_risk.locked_waste:
                detail.append(
                    "locked waste: " + ", ".join(a.contract_risk.locked_waste)
                )
            if a.contract_risk.added:
                detail.append("added: " + ", ".join(a.contract_risk.added))
            proposals.append(
                RunbookProposal(
                    runbookId=RB_CONTRACT_RECONCILE,
                    target=target,
                    rationale="Contract risk — " + "; ".join(detail),
                    expectedOutcome=(
                        f"Reconciling the entitlements of '{target}' with its "
                        "contract is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_CONTRACT_RECONCILE),
                    correlationId=correlation_id,
                )
            )

        if a.rightsizing.status == DimensionStatus.FAIL:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_CONSOLIDATE,
                    target=target,
                    rationale=a.rightsizing.rationale,
                    expectedOutcome=(
                        f"Consolidating/rebalancing seats for '{target}' is "
                        "proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_CONSOLIDATE),
                    correlationId=correlation_id,
                )
            )

        renewal_due = a.renewal.status == DimensionStatus.FAIL
        wasteful = a.spend.status == DimensionStatus.FAIL
        if renewal_due or wasteful:
            why = a.renewal.rationale if renewal_due else a.spend.rationale
            proposals.append(
                RunbookProposal(
                    runbookId=RB_RENEWAL_REVIEW,
                    target=target,
                    rationale=why,
                    expectedOutcome=(
                        f"A renewal/spend review of '{target}' is proposed pending "
                        "human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_RENEWAL_REVIEW),
                    correlationId=correlation_id,
                )
            )

    return proposals
