"""PROPOSE-ONLY runbook builders for Access & Entitlement Intelligence.

Access Intelligence never revokes a permission, disables an identity, enforces
MFA, or edits a role. It PROPOSES gated runbooks:
  * RB-AEI-REVOKE-UNUSED-PERM-001 — over-privileged identity (unused grants).
  * RB-AEI-DISABLE-DORMANT-001    — dormant identity.
  * RB-AEI-ENFORCE-MFA-001        — privileged identity without MFA.
  * RB-AEI-RIGHTSIZE-ROLE-001     — RBAC drift (roles beyond baseline).
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List

from .models import IdentityRisk, RunbookProposal

RB_REVOKE_UNUSED = "RB-AEI-REVOKE-UNUSED-PERM-001"
RB_DISABLE_DORMANT = "RB-AEI-DISABLE-DORMANT-001"
RB_ENFORCE_MFA = "RB-AEI-ENFORCE-MFA-001"
RB_RIGHTSIZE_ROLE = "RB-AEI-RIGHTSIZE-ROLE-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    identities: List[IdentityRisk],
    correlation_id: str,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []

    for r in identities[:max_per_class]:
        target = f"{r.type.value}:{r.name}"

        if r.over_privileged:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_REVOKE_UNUSED,
                    target=target,
                    rationale=r.rationale,
                    expectedOutcome=(
                        f"Revoking {len(r.unused_permissions)} unused permission(s) "
                        f"from '{target}' is proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_REVOKE_UNUSED),
                    correlationId=correlation_id,
                )
            )

        if r.dormant:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_DISABLE_DORMANT,
                    target=target,
                    rationale=f"Inactive {r.days_inactive}d.",
                    expectedOutcome=(
                        f"Disabling dormant identity '{target}' is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_DISABLE_DORMANT),
                    correlationId=correlation_id,
                )
            )

        if r.mfa_gap:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_ENFORCE_MFA,
                    target=target,
                    rationale="Privileged identity without MFA.",
                    expectedOutcome=(
                        f"Enforcing MFA on '{target}' is proposed pending human "
                        "confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_ENFORCE_MFA),
                    correlationId=correlation_id,
                )
            )

        if r.extra_roles:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_RIGHTSIZE_ROLE,
                    target=target,
                    rationale="Roles beyond baseline: " + ", ".join(r.extra_roles),
                    expectedOutcome=(
                        f"Rightsizing the roles of '{target}' to the least-privilege "
                        "baseline is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_RIGHTSIZE_ROLE),
                    correlationId=correlation_id,
                )
            )

    return proposals
