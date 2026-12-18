"""PROPOSE-ONLY runbook builders.

CCI never executes. When a collective decision is non-decisive (low consensus /
high dissent) it PROPOSES an escalation runbook; when a capability route yields a
clear top agent it PROPOSES an assignment runbook. Each proposal carries the
exact confirmation phrase a human must supply to the runbook executor.
"""

from __future__ import annotations

from typing import List, Optional

from .models import (
    CapabilityRoute,
    ConsensusResult,
    RunbookProposal,
)

RB_COLLECTIVE_ESCALATE = "RB-COLLECTIVE-ESCALATE-001"
RB_CAPABILITY_ASSIGN = "RB-CAPABILITY-ASSIGN-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def propose_escalation(
    result: ConsensusResult, correlation_id: str
) -> Optional[RunbookProposal]:
    """Propose human escalation for a non-decisive collective decision."""
    if result.decisive:
        return None
    reason_bits = []
    if result.quorum < 0.5:
        reason_bits.append(f"quorum {result.quorum:.2f} below floor")
    if result.consensus_strength < 0.66:
        reason_bits.append(f"consensus strength {result.consensus_strength:.2f} weak")
    if result.dissenting_agents:
        reason_bits.append(f"{len(result.dissenting_agents)} dissenting agent(s)")
    rationale = (
        f"Proposal '{result.proposal_id}' on topic '{result.topic}' is not decisive: "
        + "; ".join(reason_bits or ["insufficient signal"])
        + "."
    )
    return RunbookProposal(
        runbookId=RB_COLLECTIVE_ESCALATE,
        target=result.proposal_id,
        rationale=rationale,
        expectedOutcome=(
            "Human reviewer adjudicates the collective decision; no automated "
            "action is taken by CCI."
        ),
        confirmationPhrase=_phrase(RB_COLLECTIVE_ESCALATE),
        correlationId=correlation_id,
    )


def propose_assignment(
    route: CapabilityRoute, correlation_id: str
) -> Optional[RunbookProposal]:
    """Propose assigning a task for `capability` to the top-ranked agent."""
    if not route.ranked_agents:
        return None
    top = route.ranked_agents[0]
    return RunbookProposal(
        runbookId=RB_CAPABILITY_ASSIGN,
        target=top.agent_id,
        rationale=(
            f"Agent '{top.agent_id}' is the top-ranked fit for capability "
            f"'{route.capability}' (score {top.score:.3f}, reputation "
            f"{top.reputation:.2f}, load {top.active_tasks})."
        ),
        expectedOutcome=(
            f"Task requiring '{route.capability}' is proposed for assignment to "
            f"'{top.agent_id}' pending human confirmation."
        ),
        confirmationPhrase=_phrase(RB_CAPABILITY_ASSIGN),
        correlationId=correlation_id,
    )


def build_proposals(
    consensus: List[ConsensusResult],
    routes: List[CapabilityRoute],
    correlation_id: str,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    for result in consensus:
        esc = propose_escalation(result, correlation_id)
        if esc is not None:
            proposals.append(esc)
    for route in routes:
        asn = propose_assignment(route, correlation_id)
        if asn is not None:
            proposals.append(asn)
    return proposals
