"""PROPOSE-ONLY runbook recommendations.

This service NEVER executes state-changing operations. It proposes runbooks and
returns the exact confirmation phrase a human operator must supply to the
governed runbook-executor. Rotation / renewal / revocation is performed only by
that executor after the confirmation phrase + PNR preflight pass.
"""

from __future__ import annotations

from typing import List

from .models import (
    ItemAssessment,
    ItemKind,
    LifecycleState,
    RunbookProposal,
)

RB_ROTATE_SECRET = "RB-SEC-ROTATE-SECRET-001"
RB_RENEW_CERT = "RB-SEC-RENEW-CERT-001"
RB_REVOKE_EXPOSED = "RB-SEC-REVOKE-EXPOSED-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def propose(assessments: List[ItemAssessment]) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    for a in assessments:
        if a.state == LifecycleState.EXPOSED:
            proposals.append(
                RunbookProposal(
                    runbook_id=RB_REVOKE_EXPOSED,
                    title=f"Revoke & re-issue exposed {a.kind.value.lower()} '{a.name}'",
                    rationale=(
                        f"'{a.name}' in {a.source} was observed in "
                        f"code/config/logs {a.exposure_hits} time(s); it must be "
                        "revoked and re-issued."
                    ),
                    parameters={
                        "name": a.name,
                        "source": a.source,
                        "kind": a.kind.value,
                        "exposureHits": str(a.exposure_hits),
                    },
                    confirmation_phrase=_phrase(RB_REVOKE_EXPOSED),
                )
            )
            continue

        needs_action = a.state in {
            LifecycleState.EXPIRED,
            LifecycleState.EXPIRING,
            LifecycleState.ROTATION_STALE,
        }
        if not needs_action:
            continue

        if a.kind == ItemKind.CERTIFICATE:
            proposals.append(
                RunbookProposal(
                    runbook_id=RB_RENEW_CERT,
                    title=f"Renew certificate '{a.name}'",
                    rationale=(
                        f"'{a.name}' in {a.source} is {a.state.value.lower()} "
                        f"(days_to_expiry={a.days_to_expiry}); renew before expiry."
                    ),
                    parameters={
                        "name": a.name,
                        "source": a.source,
                        "daysToExpiry": str(a.days_to_expiry),
                        "state": a.state.value,
                    },
                    confirmation_phrase=_phrase(RB_RENEW_CERT),
                )
            )
        else:
            proposals.append(
                RunbookProposal(
                    runbook_id=RB_ROTATE_SECRET,
                    title=f"Rotate {a.kind.value.lower()} '{a.name}'",
                    rationale=(
                        f"'{a.name}' in {a.source} is {a.state.value.lower()} "
                        f"(days_since_rotation={a.days_since_rotation}, "
                        f"sla={a.rotation_sla_days}d); rotate to restore SLA."
                    ),
                    parameters={
                        "name": a.name,
                        "source": a.source,
                        "kind": a.kind.value,
                        "daysSinceRotation": str(a.days_since_rotation),
                        "rotationSlaDays": str(a.rotation_sla_days),
                        "state": a.state.value,
                    },
                    confirmation_phrase=_phrase(RB_ROTATE_SECRET),
                )
            )
    return proposals
