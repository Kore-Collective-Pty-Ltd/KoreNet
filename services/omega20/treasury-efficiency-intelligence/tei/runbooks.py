"""PROPOSE-ONLY runbook builders for Treasury Efficiency Intelligence.

SHADOW-MODE: this service moves no money. It PROPOSES gated runbooks a human
must confirm via the runbook executor (which additionally enforces the PNR
preflight gate):
  * RB-TEI-REBALANCE-IDLE-001        — sweep idle cash into productive use.
  * RB-TEI-DEPLOY-UNDERYIELDING-001  — redeploy under-yielding idle cash.
  * RB-TEI-REROUTE-CORRIDOR-001      — route flow via a cheaper corridor.
  * RB-TEI-RENEGOTIATE-CORRIDOR-001  — renegotiate corridor fees (material overspend).
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import (
    AccountEfficiency,
    AccountStatus,
    CorridorEfficiency,
    CorridorStatus,
    RunbookProposal,
)

RB_REBALANCE_IDLE = "RB-TEI-REBALANCE-IDLE-001"
RB_DEPLOY_UNDERYIELDING = "RB-TEI-DEPLOY-UNDERYIELDING-001"
RB_REROUTE_CORRIDOR = "RB-TEI-REROUTE-CORRIDOR-001"
RB_RENEGOTIATE_CORRIDOR = "RB-TEI-RENEGOTIATE-CORRIDOR-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    accounts: List[AccountEfficiency],
    corridors: List[CorridorEfficiency],
    settings: Settings,
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for a in accounts[:max_per_class]:
        if a.status == AccountStatus.IDLE:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_REBALANCE_IDLE,
                    target=f"account:{a.name}",
                    rationale=a.rationale,
                    expectedOutcome=(
                        f"Sweeping {a.idle_amount} {a.currency} of idle cash into "
                        "productive use is proposed pending human confirmation "
                        "(shadow-mode: no funds move without the gated runbook)."
                    ),
                    confirmationPhrase=_phrase(RB_REBALANCE_IDLE),
                    correlationId=correlation_id,
                )
            )
        elif a.status == AccountStatus.UNDERYIELDING:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_DEPLOY_UNDERYIELDING,
                    target=f"account:{a.name}",
                    rationale=a.rationale,
                    expectedOutcome=(
                        f"Redeploying {a.idle_amount} {a.currency} into a "
                        f"higher-yield instrument (+{a.opportunity_bps}bps) is "
                        "proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_DEPLOY_UNDERYIELDING),
                    correlationId=correlation_id,
                )
            )

    for c in corridors[:max_per_class]:
        if c.status != CorridorStatus.INEFFICIENT:
            continue
        proposals.append(
            RunbookProposal(
                runbookId=RB_REROUTE_CORRIDOR,
                target=f"corridor:{c.name}",
                rationale=c.rationale,
                expectedOutcome=(
                    f"Routing '{c.pair}' flow via a cheaper corridor to close the "
                    f"+{c.excess_bps}bps gap is proposed pending human confirmation."
                ),
                confirmationPhrase=_phrase(RB_REROUTE_CORRIDOR),
                correlationId=correlation_id,
            )
        )
        if c.monthly_overspend >= settings.renegotiate_materiality:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_RENEGOTIATE_CORRIDOR,
                    target=f"corridor:{c.name}",
                    rationale=(
                        f"~{c.monthly_overspend} monthly overspend on '{c.pair}' "
                        f"(>= {settings.renegotiate_materiality} materiality)."
                    ),
                    expectedOutcome=(
                        f"Renegotiating the fee schedule for '{c.pair}' is proposed "
                        "pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_RENEGOTIATE_CORRIDOR),
                    correlationId=correlation_id,
                )
            )

    return proposals
