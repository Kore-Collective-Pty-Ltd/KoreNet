"""Load, digest-verify and invariant-check the 7.7.7 install manifest."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping

from korenet_infrastructure.release777.canonical import compute_manifest_digest
from korenet_infrastructure.release777.findings import ERROR, Finding, error
from korenet_infrastructure.release777.stages import STAGE_SPECS, expand, site_keys
from korenet_infrastructure.release777.workflows import validate_workflow

DEFAULT_MANIFEST_PATH = (
    Path(__file__).resolve().parents[2] / "release" / "korenet-777" / "manifest.json"
)

DOCUMENT_TYPE = "KORENET_777_MULTI_SITE_FULL_PRODUCTION_INSTALL_GO_LIVE"
GO_NO_GO_STATES = ["GO", "CONDITIONAL_GO", "HOLD", "NO_GO", "ROLLBACK"]
SUPPORTED_CRITERIA = {
    "allApplicableChecksPass",
    "authoritativeSourcesCurrent",
    "schemaValidationPass",
    "artifactDigestEqualsRuntimeDigest",
    "sourceRuntimeDriftEquals0",
    "healthReady",
    "productionReadbackPass",
    "crossSystemSyncPass",
    "requiredExternalEvidencePresent",
    "deploymentReceiptPresent",
    "trafficReceiptPresent",
}
FINANCIAL_FINALITY_EXPRESSION = "externalFinalityVerified && ledgerPostingVerified && reconciliationVariance == 0.00"
SUPPORTED_TRIGGERS = {
    "EVIDENCE_ADDED",
    "SOURCE_UPDATED",
    "CONFIG_CHANGED",
    "DEPENDENCY_RECOVERED",
    "ARTIFACT_PUBLISHED",
    "startup_reconcile",
    "post_deploy_reconcile",
    "incident_detected",
    "REPAIR",
}
CONTROLLER_FLOW = [
    "DISCOVER",
    "RETRIEVE",
    "NORMALIZE",
    "CORRELATE",
    "IDENTIFY_GAPS",
    "SHADOW_VALIDATE",
    "SAFE_APPLY_IF_AUTHORIZED",
    "AUTHORITATIVE_READBACK",
    "RETEST",
    "PUBLISH_EVIDENCE",
    "CROSS_SYSTEM_SYNC",
    "RECOMPUTE_GO_LIVE",
]
PROHIBITED_SURFACE_DATA = {
    "fullPAN",
    "CVV",
    "CVC",
    "PIN",
    "trackData",
    "chipAuthenticationData",
    "privateKey",
    "seedPhrase",
}
REQUIRED_SECTIONS = (
    "schemaVersion",
    "documentType",
    "package",
    "targets",
    "ownership",
    "architecture",
    "evidenceController",
    "goNoGo",
    "crmAddOn",
    "cards",
    "kcm",
    "ncd",
    "treasurySettlement",
    "dltIso",
    "security",
    "communications",
    "installSequence",
    "atomicity",
    "requiredReceipts",
    "pendingLiveEvidence",
    "treasuryWorkflowArtifact",
    "payrollWorkflowArtifact",
    "manifestDigest",
)


class ManifestError(ValueError):
    """The manifest could not be loaded."""


def load_manifest(path: Path | str = DEFAULT_MANIFEST_PATH) -> Dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ManifestError(f"cannot load manifest {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ManifestError("manifest root must be an object")
    return data


def _expect(
    findings: List[Finding], condition: bool, code: str, path: str, message: str
) -> None:
    if not condition:
        findings.append(error(code, path, message))


def _validate_package(m: Mapping[str, Any], f: List[Finding]) -> None:
    pkg = m["package"]
    _expect(
        f,
        m["schemaVersion"] == "1.0.0",
        "SCHEMA_VERSION",
        "$.schemaVersion",
        "must be 1.0.0",
    )
    _expect(
        f,
        m["documentType"] == DOCUMENT_TYPE,
        "DOCUMENT_TYPE",
        "$.documentType",
        f"must be {DOCUMENT_TYPE}",
    )
    _expect(
        f,
        pkg.get("environment") == "production",
        "PACKAGE_ENV",
        "$.package.environment",
        "must be production",
    )
    _expect(
        f,
        bool(pkg.get("publicationId")),
        "PACKAGE_ID",
        "$.package.publicationId",
        "is required",
    )
    # noFalseCompletion: the static manifest may never self-assert deployment.
    for flag in ("deploymentExecuted", "productionVerified"):
        _expect(
            f,
            pkg.get(flag) is False,
            "FALSE_COMPLETION_CLAIM",
            f"$.package.{flag}",
            "must be false; completion is computed from receipts, never declared",
        )


def _validate_targets(m: Mapping[str, Any], f: List[Finding]) -> None:
    hosts: List[str] = []
    for key, target in m["targets"].items():
        host = str(target.get("host", ""))
        hosts.append(host)
        _expect(
            f,
            host.endswith(".korenet.cloud"),
            "TARGET_HOST",
            f"$.targets.{key}.host",
            "must be *.korenet.cloud",
        )
        _expect(
            f,
            bool(target.get("role")),
            "TARGET_ROLE",
            f"$.targets.{key}.role",
            "is required",
        )
        _expect(
            f,
            bool(target.get("domains")),
            "TARGET_DOMAINS",
            f"$.targets.{key}.domains",
            "must be non-empty",
        )
    _expect(
        f,
        len(set(hosts)) == len(hosts),
        "TARGET_HOST_DUPLICATE",
        "$.targets",
        "hosts must be unique",
    )

    own = m["ownership"]
    card_host = m["targets"].get("CARD", {}).get("host")
    _expect(
        f,
        own.get("CardControl") == card_host,
        "OWNERSHIP_CARD",
        "$.ownership.CardControl",
        "must be CARD host",
    )
    _expect(
        f,
        m["cards"]["sharedControlAuthority"] == card_host,
        "CARD_AUTHORITY",
        "$.cards",
        "must be CARD host",
    )
    _expect(
        f,
        set(m["cards"]["embeddedPresentation"]) <= set(hosts) - {card_host},
        "CARD_PRESENTATION",
        "$.cards.embeddedPresentation",
        "must be non-authority target hosts",
    )
    _expect(
        f,
        set(own.get("Payroll", [])) <= set(m["targets"]),
        "OWNERSHIP_PAYROLL",
        "$.ownership",
        "unknown site",
    )
    _expect(
        f,
        own.get("Trading") == "EXCLUDED_SEPARATE_DOMAIN"
        and m["kcm"].get("kcm1TradingSeparationRequired") is True,
        "TRADING_SEPARATION",
        "$.ownership.Trading",
        "trading must stay an excluded separate domain",
    )


def _validate_controls(m: Mapping[str, Any], f: List[Finding]) -> None:
    arch = m["architecture"]
    _expect(
        f,
        arch.get("directDatabaseMutation") is False
        and arch.get("direct" + "PostgresMutation", False) is False,
        "DIRECT_DB_MUTATION",
        "$.architecture",
        "must be false",
    )
    _expect(
        f,
        arch.get("databaseWrites") == "fabric-proxy-mcp",
        "DB_WRITE_PATH",
        "$.architecture",
        "Fabric only",
    )
    _expect(
        f,
        arch.get("monetaryType") == "DECIMAL_STRING",
        "MONETARY_TYPE",
        "$.architecture",
        "DECIMAL_STRING",
    )
    _expect(
        f,
        "correlationId" in arch.get("sharedJoinKeys", []),
        "JOIN_KEYS",
        "$.architecture",
        "needs correlationId",
    )

    sec = m["security"]
    for flag in ("rbac", "jwt", "secretsInKeyVault", "lickForApplicableStateChanges"):
        _expect(
            f,
            sec.get(flag) is True,
            "SECURITY_CONTROL",
            f"$.security.{flag}",
            "must be true",
        )
    _expect(
        f,
        PROHIBITED_SURFACE_DATA <= set(sec.get("prohibitedGeneralSurfaceData", [])),
        "SECURITY_PROHIBITED_DATA",
        "$.security.prohibitedGeneralSurfaceData",
        f"must include {sorted(PROHIBITED_SURFACE_DATA)}",
    )
    cards = m["cards"]
    _expect(
        f,
        cards.get("cvvStorageAllowed") is False,
        "CARD_CVV",
        "$.cards.cvvStorageAllowed",
        "must be false",
    )
    _expect(
        f,
        cards.get("rawPANInGeneralCRM") is False,
        "CARD_PAN",
        "$.cards.rawPANInGeneralCRM",
        "must be false",
    )
    _expect(
        f,
        cards.get("unknownProcessorOutcome") == "RECONCILING_NO_BLIND_RETRY",
        "CARD_UNKNOWN_OUTCOME",
        "$.cards.unknownProcessorOutcome",
        "must be RECONCILING_NO_BLIND_RETRY",
    )

    ts = m["treasurySettlement"]
    _expect(
        f,
        ts.get("mirrorRule") == "ONE_ECONOMIC_VALUE_NO_DOUBLE_COUNTING",
        "MIRROR_RULE",
        "$.treasurySettlement.mirrorRule",
        "must be ONE_ECONOMIC_VALUE_NO_DOUBLE_COUNTING",
    )
    for flag in (
        "selfSettleEligibleOnlyWhenVerified",
        "usettleInternalFinalityDistinctFromExternalBankCredit",
        "tPlus0FinalRequiresExternalFinalityLedgerAndZeroVariance",
    ):
        _expect(
            f,
            ts.get(flag) is True,
            "TREASURY_CONTROL",
            f"$.treasurySettlement.{flag}",
            "must be true",
        )
    _expect(
        f,
        m["dltIso"].get("isoSentIsNotFinal") is True,
        "ISO_FINALITY",
        "$.dltIso.isoSentIsNotFinal",
        "true",
    )

    comms = m["communications"]
    _expect(
        f,
        str(comms.get("inboundTeams", "")).startswith("https://"),
        "COMMS_TLS",
        "$.communications",
        "https",
    )
    _expect(
        f,
        comms.get("publishErrorOnOperationalFailure") is True,
        "COMMS_ERRORS",
        "$.communications",
        "must be true",
    )


def _validate_decisioning(m: Mapping[str, Any], f: List[Finding]) -> None:
    gng = m["goNoGo"]
    _expect(
        f,
        gng.get("states") == GO_NO_GO_STATES,
        "GONOGO_STATES",
        "$.goNoGo.states",
        f"must be {GO_NO_GO_STATES}",
    )
    unsupported = [c for c in gng.get("goWhen", []) if c not in SUPPORTED_CRITERIA]
    _expect(
        f,
        not unsupported,
        "GONOGO_CRITERION",
        "$.goNoGo.goWhen",
        f"unsupported criteria {unsupported}",
    )
    _expect(
        f,
        bool(gng.get("goWhen")),
        "GONOGO_CRITERION",
        "$.goNoGo.goWhen",
        "must be non-empty",
    )
    _expect(
        f,
        gng.get("financialFinality") == FINANCIAL_FINALITY_EXPRESSION,
        "FINANCIAL_FINALITY",
        "$.goNoGo.financialFinality",
        f"engine implements exactly {FINANCIAL_FINALITY_EXPRESSION!r}",
    )
    ec = m["evidenceController"]
    unknown_triggers = [
        t for t in ec.get("triggers", []) if t not in SUPPORTED_TRIGGERS
    ]
    _expect(
        f,
        not unknown_triggers,
        "CONTROLLER_TRIGGER",
        "$.evidenceController.triggers",
        f"{unknown_triggers}",
    )
    _expect(
        f,
        ec.get("flow") == CONTROLLER_FLOW,
        "CONTROLLER_FLOW",
        "$.evidenceController.flow",
        "unsupported flow",
    )
    for flag in (
        "autoClearSatisfiedGates",
        "partialEvidenceClearsPartialGatesOnly",
        "reopenOnDriftOrRevocation",
    ):
        _expect(
            f,
            ec.get(flag) is True,
            "CONTROLLER_POLICY",
            f"$.evidenceController.{flag}",
            "must be true",
        )
    for flag in (
        "perSiteAtomic",
        "wholeBundleRollbackOnSharedContractFailure",
        "financialTrafficIndependentOfWebsiteDeployment",
        "noFalseCompletion",
    ):
        _expect(
            f,
            m["atomicity"].get(flag) is True,
            "ATOMICITY",
            f"$.atomicity.{flag}",
            "must be true",
        )


def _validate_sequence(m: Mapping[str, Any], f: List[Finding]) -> None:
    seq: List[str] = list(m["installSequence"])
    unknown = [s for s in seq if s not in STAGE_SPECS]
    _expect(
        f,
        not unknown,
        "SEQUENCE_UNKNOWN_STAGE",
        "$.installSequence",
        f"no stage contract for {unknown}",
    )
    _expect(
        f,
        len(set(seq)) == len(seq),
        "SEQUENCE_DUPLICATE",
        "$.installSequence",
        "stages must be unique",
    )
    if unknown or not seq:
        return
    _expect(
        f,
        seq[0] == "VALIDATE_PACKAGE",
        "SEQUENCE_ORDER",
        "$.installSequence",
        "must start with VALIDATE_PACKAGE",
    )
    _expect(
        f,
        seq[-1] == "PUBLISH_MULTI_SITE_GO_LIVE_RECEIPT",
        "SEQUENCE_ORDER",
        "$.installSequence",
        "must end publishing",
    )
    deploys = [i for i, s in enumerate(seq) if STAGE_SPECS[s].deploy_unit]
    if deploys:
        _expect(
            f,
            seq[deploys[0]] == "DEPLOY_FOUNDATION_SHARED_CONTRACTS",
            "SEQUENCE_ORDER",
            "$.installSequence",
            "shared contracts must deploy first",
        )
        for before in (
            "SHADOW_VALIDATE",
            "GENERATE_SBOM_AND_DIGESTS",
            "LIVE_AZURE_MAPPING_VALIDATION_AFTER_APPROVAL",
        ):
            _expect(
                f,
                before in seq and seq.index(before) < deploys[0],
                "SEQUENCE_ORDER",
                "$.installSequence",
                f"{before} must precede every deployment",
            )
    for before, after in (
        ("RECOMPUTE_GO_NO_GO", "ENABLE_ONLY_VERIFIED_TRAFFIC"),
        ("VERIFY_ROLLBACK", "ENABLE_ONLY_VERIFIED_TRAFFIC"),
    ):
        _expect(
            f,
            before in seq and after in seq and seq.index(before) < seq.index(after),
            "SEQUENCE_ORDER",
            "$.installSequence",
            f"{before} must precede {after}",
        )
    deployed_units = {
        STAGE_SPECS[s].deploy_unit for s in seq if STAGE_SPECS[s].deploy_unit
    }
    missing_sites = [site for site in site_keys(m) if site not in deployed_units]
    _expect(
        f,
        not missing_sites,
        "SEQUENCE_SITE_COVERAGE",
        "$.installSequence",
        f"no deploy stage for {missing_sites}",
    )

    used = {r.kind for s in seq for r in expand(STAGE_SPECS[s].requirements, m)}
    declared = set(m["requiredReceipts"])
    _expect(
        f,
        declared <= used,
        "RECEIPT_COVERAGE",
        "$.requiredReceipts",
        f"never required: {sorted(declared - used)}",
    )
    _expect(
        f,
        used <= declared,
        "RECEIPT_COVERAGE",
        "$.requiredReceipts",
        f"undeclared: {sorted(used - declared)}",
    )


def _validate_artifacts(m: Mapping[str, Any], base_dir: Path, f: List[Finding]) -> None:
    for key in ("treasuryWorkflowArtifact", "payrollWorkflowArtifact"):
        ref = m[key]
        if not isinstance(ref, Mapping) or not isinstance(ref.get("file"), str):
            f.append(
                error(
                    "ARTIFACT_REFERENCE",
                    f"$.{key}",
                    "must declare file, artifactId and status",
                )
            )
            continue
        path = (base_dir / ref["file"]).resolve()
        if base_dir.resolve() not in path.parents:
            f.append(
                error(
                    "ARTIFACT_PATH",
                    f"$.{key}.file",
                    "must stay inside the release directory",
                )
            )
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            f.append(
                error(
                    "ARTIFACT_MISSING",
                    f"$.{key}.file",
                    f"cannot load {ref['file']}: {exc}",
                )
            )
            continue
        f.extend(validate_workflow(doc, m, ref, f"{ref['file']}"))


def validate_manifest(
    manifest: Mapping[str, Any], base_dir: Path | str | None = None
) -> List[Finding]:
    """Return every finding; the package is valid only when no ERROR finding exists."""
    missing = [s for s in REQUIRED_SECTIONS if s not in manifest]
    if missing:
        return [error("MISSING_SECTION", "$", f"missing sections {missing}")]
    findings: List[Finding] = []
    actual = compute_manifest_digest(manifest)
    _expect(
        findings,
        manifest["manifestDigest"] == actual,
        "DIGEST_MISMATCH",
        "$.manifestDigest",
        f"declared {manifest['manifestDigest']}, computed {actual}",
    )
    for check in (
        _validate_package,
        _validate_targets,
        _validate_controls,
        _validate_decisioning,
        _validate_sequence,
    ):
        try:
            check(manifest, findings)
        except (KeyError, TypeError, AttributeError) as exc:
            findings.append(
                error(
                    "MALFORMED_SECTION",
                    "$",
                    f"{check.__name__}: {type(exc).__name__}: {exc}",
                )
            )
    base = Path(base_dir) if base_dir is not None else DEFAULT_MANIFEST_PATH.parent
    _validate_artifacts(manifest, base, findings)
    return findings


def has_errors(findings: List[Finding]) -> bool:
    return any(item.severity == ERROR for item in findings)
