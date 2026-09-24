"""PROPOSE-ONLY runbook builders for Settlement & Payment Risk Intelligence.

SHADOW-MODE: this service settles nothing and moves no money. It PROPOSES gated
runbooks a human settlement/treasury officer must confirm:
  * RB-SETRISK-ROUTE-CLS-001        — a CLS-eligible pair settling outside CLS.
  * RB-SETRISK-MITIGATE-HERSTATT-001 — material principal (Herstatt) exposure.
  * RB-SETRISK-ESCALATE-FAILRISK-001 — a HIGH failed-trade forecast.
  * RB-SETRISK-CHASE-CONFIRMATION-001 — an unconfirmed leg approaching cutoff.
"""

from __future__ import annotations

from typing import List

from .models import FailBucket, ObligationRisk, RunbookProposal

RB_ROUTE_CLS = "RB-SETRISK-ROUTE-CLS-001"
RB_MITIGATE_HERSTATT = "RB-SETRISK-MITIGATE-HERSTATT-001"
RB_ESCALATE_FAILRISK = "RB-SETRISK-ESCALATE-FAILRISK-001"
RB_CHASE_CONFIRMATION = "RB-SETRISK-CHASE-CONFIRMATION-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    obligations: List[ObligationRisk],
    correlation_id: str,
    max_items: int = 200,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for r in obligations[:max_items]:
        target = f"{r.counterparty}:{r.reference}"

        if r.cls_gap:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_ROUTE_CLS,
                    target=target,
                    rationale=(
                        f"{r.pay_currency}/{r.receive_currency} is CLS-eligible with a "
                        f"CLS-member counterparty but is settling via {r.method.value}."
                    ),
                    expectedOutcome=(
                        f"Routing '{target}' to CLS (PvP) to eliminate Herstatt risk "
                        "is proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_ROUTE_CLS),
                    correlationId=correlation_id,
                )
            )

        if r.herstatt_risk:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_MITIGATE_HERSTATT,
                    target=target,
                    rationale=(
                        f"Non-PvP leg exposes {r.herstatt_exposure} {r.pay_currency} of "
                        "principal during the settlement-timing window."
                    ),
                    expectedOutcome=(
                        f"Mitigating principal exposure on '{target}' (PvP routing / "
                        "holding the pay leg / obtaining PoP) is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_MITIGATE_HERSTATT),
                    correlationId=correlation_id,
                )
            )

        if r.fail_bucket == FailBucket.HIGH:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_ESCALATE_FAILRISK,
                    target=target,
                    rationale=(
                        f"HIGH failed-trade forecast on {r.reference}: "
                        f"{r.rationale}."
                    ),
                    expectedOutcome=(
                        f"Escalating the high fail-risk obligation '{target}' is "
                        "proposed."
                    ),
                    confirmationPhrase=_phrase(RB_ESCALATE_FAILRISK),
                    correlationId=correlation_id,
                )
            )
        elif r.fail_bucket == FailBucket.MEDIUM:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_CHASE_CONFIRMATION,
                    target=target,
                    rationale=(
                        f"Unconfirmed/unaffirmed leg {r.reference} approaching cutoff."
                    ),
                    expectedOutcome=(
                        f"Chasing confirmation/affirmation for '{target}' with the "
                        "counterparty is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_CHASE_CONFIRMATION),
                    correlationId=correlation_id,
                )
            )

    return proposals
