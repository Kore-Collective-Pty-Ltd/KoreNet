"""PROPOSE-ONLY runbook proposals for Corridor Performance Intelligence.

The service posts nothing and reroutes/reprices/throttles nothing. Each proposal
names a gated runbook a human operations officer may confirm via the runbook
executor (which additionally enforces the PNR preflight gate). It carries the
exact confirmation phrase; execution happens out of band.
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import CorridorScore, CorridorStatus, RunbookProposal

RB_REROUTE_CORRIDOR = "RB-COR-REROUTE-CORRIDOR-001"
RB_RAISE_SLA_ALERT = "RB-COR-RAISE-SLA-ALERT-001"
RB_RENEGOTIATE_FEE = "RB-COR-RENEGOTIATE-FEE-001"
RB_THROTTLE_CORRIDOR = "RB-COR-THROTTLE-CORRIDOR-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    corridors: List[CorridorScore],
    settings: Settings,
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    """Derive PROPOSE-ONLY runbook proposals from scored corridors."""
    proposals: List[RunbookProposal] = []
    counts = {
        RB_REROUTE_CORRIDOR: 0,
        RB_RAISE_SLA_ALERT: 0,
        RB_RENEGOTIATE_FEE: 0,
        RB_THROTTLE_CORRIDOR: 0,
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

    for c in corridors:
        # Reliability SLA miss -> propose rerouting away from this corridor.
        if c.success_rate < settings.min_success_rate:
            _add(
                RB_REROUTE_CORRIDOR,
                c.route_key,
                (
                    f"corridor {c.corridor_id} success rate {c.success_rate} "
                    f"below floor {settings.min_success_rate}"
                ),
                "reroute traffic to a higher-reliability corridor on this route",
            )
        # Latency SLA breach -> propose raising an SLA alert.
        if c.latency_breach:
            _add(
                RB_RAISE_SLA_ALERT,
                c.route_key,
                (
                    f"corridor {c.corridor_id} p95 {c.p95_ms}ms over target "
                    f"{c.target_p95_ms}ms"
                ),
                "raise a latency SLA alert with the corridor operator",
            )
        # Economics degraded -> propose fee/spread renegotiation.
        if c.cost_breach or c.spread_breach:
            _add(
                RB_RENEGOTIATE_FEE,
                c.route_key,
                (
                    f"corridor {c.corridor_id} cost ratio {c.cost_ratio} / "
                    f"FX spread {c.fx_spread_bps}bps uncompetitive"
                ),
                "renegotiate corridor fees / FX spread with the provider",
            )
        # Degraded reliability variance (elevated tail latency) -> throttle.
        if (
            c.status == CorridorStatus.DEGRADED
            and c.tail_ratio >= settings.max_tail_ratio
        ):
            _add(
                RB_THROTTLE_CORRIDOR,
                c.route_key,
                (
                    f"corridor {c.corridor_id} tail ratio {c.tail_ratio} "
                    "elevated (unstable latency)"
                ),
                "throttle corridor volume pending stability review",
            )

    return proposals
