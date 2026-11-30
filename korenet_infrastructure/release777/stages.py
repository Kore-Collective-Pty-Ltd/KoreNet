"""Install-stage contract: which receipts complete each manifest installSequence stage.

Scopes:
  * a site key from ``targets`` (CRM, KCM1, KCM2, CARD, NCD)
  * ``SHARED`` / ``TREASURY`` / ``PAYROLL`` - non-site deploy units
  * ``BUNDLE`` - the whole multi-site installation
  * ``EACH_SITE`` - expanded to every site key in ``targets``
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

SHARED = "SHARED"
TREASURY = "TREASURY"
PAYROLL = "PAYROLL"
BUNDLE = "BUNDLE"
EACH_SITE = "EACH_SITE"
NON_SITE_UNITS: Tuple[str, ...] = (SHARED, TREASURY, PAYROLL)

EXTERNAL_EVIDENCE_KIND = "external-evidence"

COMPUTED = "COMPUTED"
EVIDENCE = "EVIDENCE"


@dataclass(frozen=True)
class Requirement:
    kind: str
    scope: str


@dataclass(frozen=True)
class StageSpec:
    name: str
    mode: str
    requirements: Tuple[Requirement, ...] = ()
    gated: bool = False
    deploy_unit: Optional[str] = None

    @property
    def runbook_id(self) -> str:
        return "RB-K777-" + self.name.replace("_", "-")


def _deploy(name: str, unit: str) -> StageSpec:
    return StageSpec(
        name,
        EVIDENCE,
        (
            Requirement("deployment-receipts", unit),
            Requirement("rollout-receipts", unit),
        ),
        gated=True,
        deploy_unit=unit,
    )


_SPECS: Tuple[StageSpec, ...] = (
    StageSpec("VALIDATE_PACKAGE", COMPUTED),
    StageSpec(
        "LIVE_AZURE_MAPPING_VALIDATION_AFTER_APPROVAL",
        EVIDENCE,
        (
            Requirement("identity-authorization", BUNDLE),
            Requirement("live-azure-mappings", BUNDLE),
        ),
        gated=True,
    ),
    StageSpec(
        "BUILD_ALL_SITE_ARTIFACTS",
        EVIDENCE,
        (
            Requirement("repository-paths", EACH_SITE),
            Requirement("commit-pr", BUNDLE),
            Requirement("test-runs", EACH_SITE),
        ),
    ),
    StageSpec(
        "GENERATE_SBOM_AND_DIGESTS",
        EVIDENCE,
        (Requirement("SBOMs", EACH_SITE), Requirement("artifact-digests", EACH_SITE)),
    ),
    StageSpec("SHADOW_VALIDATE", EVIDENCE, (Requirement("test-runs", EACH_SITE),)),
    _deploy("DEPLOY_FOUNDATION_SHARED_CONTRACTS", SHARED),
    _deploy("DEPLOY_TREASURY_WORKFLOW", TREASURY),
    _deploy("DEPLOY_NCD", "NCD"),
    _deploy("DEPLOY_CARD_CONTROL", "CARD"),
    _deploy("DEPLOY_PAYROLL_WORKFLOW", PAYROLL),
    _deploy("DEPLOY_KCM1", "KCM1"),
    _deploy("DEPLOY_KCM2", "KCM2"),
    _deploy("DEPLOY_CRM_CONTROL_CENTRE", "CRM"),
    StageSpec(
        "READBACK_EACH_SITE",
        EVIDENCE,
        (
            Requirement("production-readback", EACH_SITE),
            Requirement("runtime-health", EACH_SITE),
            Requirement("drift-reports", EACH_SITE),
            Requirement("treasury-workflow-readback", TREASURY),
            Requirement("payroll-readiness-readback", PAYROLL),
        ),
    ),
    StageSpec(
        "RUN_PER_SITE_ACCEPTANCE",
        EVIDENCE,
        (
            Requirement("test-runs", EACH_SITE),
            Requirement("repair-tests", EACH_SITE),
            Requirement("treasury-zero-double-count-check", TREASURY),
            Requirement("payroll-release-integration-test", PAYROLL),
        ),
    ),
    StageSpec(
        "RUN_CROSS_SITE_SYNC_TESTS",
        EVIDENCE,
        (Requirement("cross-system-sync", BUNDLE),),
    ),
    StageSpec(
        "VERIFY_ROLLBACK", EVIDENCE, (Requirement("rollback-verification", EACH_SITE),)
    ),
    StageSpec("RECOMPUTE_GO_NO_GO", COMPUTED),
    StageSpec(
        "ENABLE_ONLY_VERIFIED_TRAFFIC",
        EVIDENCE,
        (Requirement("traffic-enable-receipts", EACH_SITE),),
        gated=True,
    ),
    StageSpec(
        "PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT",
        EVIDENCE,
        (Requirement("go-live-receipts", BUNDLE),),
        gated=True,
    ),
)

STAGE_SPECS: Dict[str, StageSpec] = {spec.name: spec for spec in _SPECS}
DEPLOY_STAGE_BY_UNIT: Dict[str, str] = {
    spec.deploy_unit: spec.name for spec in _SPECS if spec.deploy_unit is not None
}

READBACK_STAGE = "READBACK_EACH_SITE"
DIGEST_STAGE = "GENERATE_SBOM_AND_DIGESTS"
SYNC_STAGE = "RUN_CROSS_SITE_SYNC_TESTS"
TRAFFIC_STAGE = "ENABLE_ONLY_VERIFIED_TRAFFIC"
PUBLISH_STAGE = "PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT"
ACCEPTANCE_STAGE = "RUN_PER_SITE_ACCEPTANCE"


def site_keys(manifest: Mapping) -> List[str]:
    return list(manifest["targets"].keys())


def valid_scopes(manifest: Mapping) -> List[str]:
    return site_keys(manifest) + list(NON_SITE_UNITS) + [BUNDLE]


def expand(requirements: Sequence[Requirement], manifest: Mapping) -> List[Requirement]:
    expanded: List[Requirement] = []
    for requirement in requirements:
        if requirement.scope == EACH_SITE:
            expanded.extend(
                Requirement(requirement.kind, site) for site in site_keys(manifest)
            )
        else:
            expanded.append(requirement)
    return expanded


def confirmation_phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
