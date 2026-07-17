"""PROPOSE-ONLY runbook builders for Dependency & Supply-Chain Intelligence.

Supply-Chain Intelligence never patches, upgrades, replaces, or blocks a
component. It PROPOSES gated runbooks:
  * RB-SCI-PATCH-CVE-001         — fixable critical/high CVE (fixed version known).
  * RB-SCI-UPGRADE-COMPONENT-001 — component behind baseline or CVE without a fix.
  * RB-SCI-REPLACE-LICENSE-RISK-001 — denied-license component.
  * RB-SCI-BLOCK-UNATTESTED-001  — missing provenance attestation.
Each proposal carries the exact confirmation phrase for the runbook executor
(which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List, Set

from .models import (
    ComponentRisk,
    LicenseStatus,
    RunbookProposal,
    SbomDiff,
)

RB_PATCH = "RB-SCI-PATCH-CVE-001"
RB_UPGRADE = "RB-SCI-UPGRADE-COMPONENT-001"
RB_REPLACE_LICENSE = "RB-SCI-REPLACE-LICENSE-RISK-001"
RB_BLOCK_UNATTESTED = "RB-SCI-BLOCK-UNATTESTED-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def build_proposals(
    components: List[ComponentRisk],
    sbom_diff: SbomDiff,
    correlation_id: str,
    require_attestation: bool,
    max_per_class: int = 100,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    changed_names: Set[str] = {c.split(":", 1)[0] for c in sbom_diff.version_changed}

    for r in components[:max_per_class]:
        target = f"{r.name}@{r.version}"

        if r.fixable:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_PATCH,
                    target=target,
                    rationale=r.rationale,
                    expectedOutcome=(
                        f"Patching '{target}' to the fixed version is proposed "
                        "pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_PATCH),
                    correlationId=correlation_id,
                )
            )

        cve_without_fix = (r.critical_count + r.high_count) > 0 and not r.fixable
        if r.name in changed_names or cve_without_fix:
            why = (
                "component is behind its SBOM baseline"
                if r.name in changed_names
                else "critical/high CVE with no published fix"
            )
            proposals.append(
                RunbookProposal(
                    runbookId=RB_UPGRADE,
                    target=target,
                    rationale=why,
                    expectedOutcome=(
                        f"Upgrading '{target}' to a supported release is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_UPGRADE),
                    correlationId=correlation_id,
                )
            )

        if r.license_status == LicenseStatus.DENIED:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_REPLACE_LICENSE,
                    target=target,
                    rationale=r.rationale,
                    expectedOutcome=(
                        f"Replacing '{target}' with a compliant-license alternative "
                        "is proposed."
                    ),
                    confirmationPhrase=_phrase(RB_REPLACE_LICENSE),
                    correlationId=correlation_id,
                )
            )

        if require_attestation and not r.attested:
            proposals.append(
                RunbookProposal(
                    runbookId=RB_BLOCK_UNATTESTED,
                    target=target,
                    rationale="No provenance attestation for this component.",
                    expectedOutcome=(
                        f"Blocking unattested component '{target}' from the build "
                        "is proposed pending human confirmation."
                    ),
                    confirmationPhrase=_phrase(RB_BLOCK_UNATTESTED),
                    correlationId=correlation_id,
                )
            )

    return proposals
