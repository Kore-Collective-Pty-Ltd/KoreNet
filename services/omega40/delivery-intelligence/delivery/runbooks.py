"""PROPOSE-ONLY runbook proposals for Delivery Intelligence.

The service moves nothing and changes no routing. Each proposal names a gated
runbook a human logistics / operations officer may confirm via the runbook
executor (which additionally enforces the PNR preflight gate). It carries the
exact confirmation phrase; execution happens out of band.
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import RunbookProposal, ShipmentScore, ShipmentStatus

RB_REROUTE_LANE = "RB-DELIVERY-REROUTE-LANE-001"
RB_INVESTIGATE_LATE = "RB-DELIVERY-INVESTIGATE-LATE-001"
RB_RETRY_FAILED = "RB-DELIVERY-RETRY-FAILED-001"
RB_REVIEW_CARRIER = "RB-DELIVERY-REVIEW-CARRIER-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    shipments: List[ShipmentScore],
    settings: Settings,
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    """Derive PROPOSE-ONLY runbook proposals from scored shipments."""
    proposals: List[RunbookProposal] = []
    counts = {
        RB_REROUTE_LANE: 0,
        RB_INVESTIGATE_LATE: 0,
        RB_RETRY_FAILED: 0,
        RB_REVIEW_CARRIER: 0,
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

    for s in shipments:
        # Terminal failure -> propose a retry / recovery action.
        if s.status == ShipmentStatus.FAILING:
            _add(
                RB_RETRY_FAILED,
                s.shipment_id,
                (
                    f"shipment {s.shipment_id} in terminal state "
                    f"{s.shipment_status}"
                ),
                "retry or recover the failed shipment via the carrier",
            )
            continue
        # Overdue in-transit -> propose rerouting the lane.
        if s.overdue:
            _add(
                RB_REROUTE_LANE,
                s.lane_key,
                (
                    f"shipment {s.shipment_id} in transit {s.transit_hours}h "
                    f"over SLA {s.max_transit_hours}h on lane {s.lane_key}"
                ),
                "reroute the lane or escalate to the carrier",
            )
        # Delivered late or degraded -> propose a late-delivery investigation.
        if s.status == ShipmentStatus.DEGRADED or s.on_time is False:
            _add(
                RB_INVESTIGATE_LATE,
                s.shipment_id,
                (
                    f"shipment {s.shipment_id} delivered late / degraded: "
                    f"{s.rationale}"
                ),
                "open a late-delivery investigation for the lane",
            )
        # At-risk in-transit -> propose a carrier performance review.
        if s.at_risk:
            _add(
                RB_REVIEW_CARRIER,
                s.lane_key,
                (
                    f"shipment {s.shipment_id} at risk: {s.rationale} "
                    f"(carrier {s.carrier or 'unknown'})"
                ),
                "review carrier performance on the at-risk lane",
            )

    return proposals
