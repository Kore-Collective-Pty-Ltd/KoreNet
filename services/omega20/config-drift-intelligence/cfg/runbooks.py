"""PROPOSE-ONLY runbook recommendations.

This service NEVER executes state-changing operations. It proposes runbooks and
returns the exact confirmation phrase a human operator must supply to the
governed runbook-executor. Reconciliation, IaC import, and applies are performed
only by that executor after the confirmation phrase + PNR preflight pass.
"""

from __future__ import annotations

from typing import List

from .models import DriftState, ResourceAssessment, RunbookProposal

RB_RECONCILE = "RB-CFG-RECONCILE-001"
RB_IMPORT_TO_IAC = "RB-CFG-IMPORT-TO-IAC-001"
RB_SCHEDULE_RECONCILE = "RB-CFG-SCHEDULE-RECONCILE-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def propose(assessments: List[ResourceAssessment]) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    for a in assessments:
        ref = f"{a.namespace}/{a.kind.value.lower()}/{a.name}"
        if a.state == DriftState.DRIFTED:
            proposals.append(
                RunbookProposal(
                    runbook_id=RB_RECONCILE,
                    title=f"Reconcile drifted {a.kind.value.lower()} '{a.name}'",
                    rationale=(
                        f"{ref} has {a.drifted_field_count}/{a.total_field_count} "
                        f"field(s) drifted (fraction {a.drift_fraction}"
                        f"{', sensitive' if a.sensitive_drift else ''}); "
                        f"reapply the desired {a.managed_by} definition."
                    ),
                    parameters={
                        "name": a.name,
                        "kind": a.kind.value,
                        "namespace": a.namespace,
                        "managedBy": a.managed_by,
                        "driftedFieldCount": str(a.drifted_field_count),
                        "sensitiveDrift": str(a.sensitive_drift).lower(),
                    },
                    confirmation_phrase=_phrase(RB_RECONCILE),
                )
            )
        elif a.state == DriftState.UNMANAGED:
            proposals.append(
                RunbookProposal(
                    runbook_id=RB_IMPORT_TO_IAC,
                    title=f"Import unmanaged {a.kind.value.lower()} '{a.name}' into IaC",
                    rationale=(
                        f"{ref} is not under IaC control "
                        f"(managed_by={a.managed_by!r}); import it into the "
                        "source-of-truth repo so drift can be detected and reconciled."
                    ),
                    parameters={
                        "name": a.name,
                        "kind": a.kind.value,
                        "namespace": a.namespace,
                        "managedBy": a.managed_by,
                    },
                    confirmation_phrase=_phrase(RB_IMPORT_TO_IAC),
                )
            )
        elif a.state == DriftState.RECONCILE_STALE:
            proposals.append(
                RunbookProposal(
                    runbook_id=RB_SCHEDULE_RECONCILE,
                    title=f"Schedule reconcile for '{a.name}'",
                    rationale=(
                        f"{ref} reconcile is stale "
                        f"(days_since_reconcile={a.days_since_reconcile}, "
                        f"sla={a.reconcile_sla_days}d); schedule a reconcile pass."
                    ),
                    parameters={
                        "name": a.name,
                        "kind": a.kind.value,
                        "namespace": a.namespace,
                        "daysSinceReconcile": str(a.days_since_reconcile),
                        "reconcileSlaDays": str(a.reconcile_sla_days),
                    },
                    confirmation_phrase=_phrase(RB_SCHEDULE_RECONCILE),
                )
            )
    return proposals
