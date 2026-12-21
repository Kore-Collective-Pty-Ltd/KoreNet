"""PROPOSE-ONLY runbook recommendations.

This service NEVER executes state-changing operations. It proposes runbooks and
returns the exact confirmation phrase a human operator must supply to the
governed runbook-executor. Redundancy changes, decoupling, and drills are
performed only by that executor after the confirmation phrase + PNR preflight.
"""

from __future__ import annotations

from typing import List

from .models import NodeAssessment, ResilienceState, RunbookProposal

RB_ADD_REDUNDANCY = "RB-RES-ADD-REDUNDANCY-001"
RB_DECOUPLE_DEPENDENCY = "RB-RES-DECOUPLE-DEPENDENCY-001"
RB_SCHEDULE_DRILL = "RB-RES-SCHEDULE-DRILL-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def propose(assessments: List[NodeAssessment]) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    for a in assessments:
        if a.state == ResilienceState.SPOF:
            proposals.append(
                RunbookProposal(
                    runbook_id=RB_ADD_REDUNDANCY,
                    title=f"Add redundancy for single point of failure '{a.name}'",
                    rationale=(
                        f"'{a.name}' has {a.blast_radius} transitive dependent(s) "
                        f"but is not redundant (redundant={a.redundant}); add "
                        "replicas and a PodDisruptionBudget."
                    ),
                    parameters={
                        "name": a.name,
                        "tier": a.tier.value,
                        "blastRadius": str(a.blast_radius),
                    },
                    confirmation_phrase=_phrase(RB_ADD_REDUNDANCY),
                )
            )
        elif a.state == ResilienceState.HIGH_BLAST_RADIUS:
            proposals.append(
                RunbookProposal(
                    runbook_id=RB_DECOUPLE_DEPENDENCY,
                    title=f"Reduce blast radius of '{a.name}'",
                    rationale=(
                        f"'{a.name}' would take down {a.blast_radius} service(s) "
                        f"(fraction {a.blast_radius_fraction}); introduce "
                        "bulkheads/circuit-breakers or decouple dependents."
                    ),
                    parameters={
                        "name": a.name,
                        "blastRadius": str(a.blast_radius),
                        "blastRadiusFraction": str(a.blast_radius_fraction),
                    },
                    confirmation_phrase=_phrase(RB_DECOUPLE_DEPENDENCY),
                )
            )
        elif a.state == ResilienceState.DRILL_STALE:
            proposals.append(
                RunbookProposal(
                    runbook_id=RB_SCHEDULE_DRILL,
                    title=f"Schedule a resilience drill for '{a.name}'",
                    rationale=(
                        f"'{a.name}' drill is stale "
                        f"(days_since_drill={a.days_since_drill}, "
                        f"sla={a.drill_sla_days}d); schedule a chaos/failover drill."
                    ),
                    parameters={
                        "name": a.name,
                        "daysSinceDrill": str(a.days_since_drill),
                        "drillSlaDays": str(a.drill_sla_days),
                    },
                    confirmation_phrase=_phrase(RB_SCHEDULE_DRILL),
                )
            )
    return proposals
