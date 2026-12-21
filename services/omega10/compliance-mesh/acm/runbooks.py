"""PROPOSE-ONLY compliance remediation runbooks.

ACM makes no compliance decision and executes nothing. From the compliance
posture it PROPOSES approved, gated runbooks (party hold review, KYC
remediation, SAR-filing review) and returns the EXACT confirmation phrase. A
human compliance officer + the runbook-executor act — ACM never holds a party,
files a SAR, or blocks a payment.
"""

from __future__ import annotations

from typing import List

from .models import (
    KycGap,
    MonitoringAlert,
    MonitoringRule,
    ObligationStatus,
    RemediationProposal,
    ScreeningHit,
)

APPROVED_RUNBOOKS = {
    "RB-COMPLIANCE-HOLD-001",  # place a party under compliance hold (review)
    "RB-KYC-REMEDIATE-001",  # open a KYC remediation case
    "RB-SAR-FILE-001",  # open a SAR-filing review case
    "RB-OBLIGATION-ESCALATE-001",  # escalate an overdue regulatory obligation
}


class RemediationProposer:
    def propose(
        self,
        correlation_id: str,
        screening_hits: List[ScreeningHit],
        kyc_gaps: List[KycGap],
        alerts: List[MonitoringAlert],
        obligations: List[ObligationStatus],
    ) -> List[RemediationProposal]:
        proposals: List[RemediationProposal] = []
        seen: set[tuple] = set()

        def add(
            runbook_id: str, target: str, rationale: str, expected: str, addresses: str
        ) -> None:
            key = (runbook_id, target)
            if key in seen:
                return
            seen.add(key)
            proposals.append(
                RemediationProposal(
                    runbookId=runbook_id,
                    target=target,
                    rationale=rationale,
                    expectedOutcome=expected,
                    confirmationPhrase=f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
                    correlationId=correlation_id,
                    addresses=addresses,
                )
            )

        # Sanctions/PEP hits -> compliance hold review.
        for hit in screening_hits:
            add(
                "RB-COMPLIANCE-HOLD-001",
                hit.party_id,
                f"Party '{hit.party_name}' matched {hit.list_type.value} entry "
                f"'{hit.watchlist_name}' (score {hit.score}, on '{hit.matched_on}').",
                "Open a compliance hold review for the party after human confirmation.",
                f"screening:{hit.watchlist_id}",
            )

        # KYC gaps -> KYC remediation.
        for gap in kyc_gaps:
            if gap.flagged:
                add(
                    "RB-KYC-REMEDIATE-001",
                    gap.party_id,
                    f"Party '{gap.party_name}' KYC completeness {gap.completeness} is below "
                    f"floor; missing: {', '.join(gap.missing_fields)}.",
                    "Open a KYC remediation case for the missing fields after human confirmation.",
                    f"kyc:{gap.party_id}",
                )

        # High-severity monitoring alerts -> SAR-filing review.
        for alert in alerts:
            if (
                alert.rule
                in (MonitoringRule.STRUCTURING, MonitoringRule.HIGH_RISK_JURISDICTION)
                or alert.risk_score >= 0.8
            ):
                add(
                    "RB-SAR-FILE-001",
                    alert.party_id,
                    f"{alert.rule.value} alert (risk {alert.risk_score}): {alert.detail}",
                    "Open a SAR-filing review case for the party after human confirmation.",
                    f"alert:{alert.alert_id}",
                )

        # Overdue obligations -> escalation.
        for ob in obligations:
            if ob.overdue:
                add(
                    "RB-OBLIGATION-ESCALATE-001",
                    ob.id,
                    f"Regulatory obligation '{ob.name}' ({ob.regulator}) is overdue "
                    f"(due {ob.due_date.isoformat()}).",
                    "Escalate the overdue regulatory obligation after human confirmation.",
                    f"obligation:{ob.id}",
                )

        return proposals
