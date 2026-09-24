"""PROPOSE-ONLY runbook proposals for Customer Journey / CX Intelligence.

The service posts nothing and changes no customer journey, product surface or
messaging. Each proposal names a gated runbook a human CX / operations officer
may confirm via the runbook executor (which additionally enforces the PNR
preflight gate). It carries the exact confirmation phrase; execution happens
out of band.
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import FunnelScore, JourneyStatus, RunbookProposal

RB_NUDGE_ACTIVATION = "RB-CX-NUDGE-ACTIVATION-001"
RB_SIMPLIFY_STEP = "RB-CX-SIMPLIFY-STEP-001"
RB_ESCALATE_FRICTION = "RB-CX-ESCALATE-FRICTION-001"
RB_TRIGGER_OUTREACH = "RB-CX-TRIGGER-OUTREACH-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    funnels: List[FunnelScore],
    settings: Settings,
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    """Derive PROPOSE-ONLY runbook proposals from scored funnels."""
    proposals: List[RunbookProposal] = []
    counts = {
        RB_NUDGE_ACTIVATION: 0,
        RB_SIMPLIFY_STEP: 0,
        RB_ESCALATE_FRICTION: 0,
        RB_TRIGGER_OUTREACH: 0,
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

    for f in funnels:
        # Activation SLA miss -> propose an activation nudge campaign.
        if f.activation_breach:
            _add(
                RB_NUDGE_ACTIVATION,
                f.journey_key,
                (
                    f"funnel {f.funnel_id} activation rate {f.activation_rate} "
                    f"below floor {f.min_activation_rate}"
                ),
                "trigger an activation nudge for pre-activation customers",
            )
        # Worst-stage drop-off SLA breach -> propose simplifying that step.
        if f.dropoff_breach:
            _add(
                RB_SIMPLIFY_STEP,
                f"{f.journey_key}#{f.worst_dropoff_stage_id}",
                (
                    f"funnel {f.funnel_id} stage {f.worst_dropoff_stage_id} "
                    f"drop-off {f.worst_dropoff_rate} over ceiling "
                    f"{f.max_dropoff_rate}"
                ),
                "simplify / instrument the highest-drop-off journey step",
            )
        # Excess friction or slow time-to-value -> propose CX escalation.
        if f.friction_breach or f.ttv_breach:
            _add(
                RB_ESCALATE_FRICTION,
                f.journey_key,
                (
                    f"funnel {f.funnel_id} friction density {f.friction_density} "
                    f"/ time-to-value {f.time_to_value_hours}h experience-degraded"
                ),
                "escalate journey friction to the CX remediation queue",
            )
        # Degraded funnel with weak end-to-end conversion -> proactive outreach.
        if f.status == JourneyStatus.DEGRADED and f.conversion_weak:
            _add(
                RB_TRIGGER_OUTREACH,
                f.journey_key,
                (
                    f"funnel {f.funnel_id} conversion {f.conversion_rate} "
                    f"below floor {f.min_conversion_rate}"
                ),
                "trigger proactive customer outreach for the weak cohort",
            )

    return proposals
