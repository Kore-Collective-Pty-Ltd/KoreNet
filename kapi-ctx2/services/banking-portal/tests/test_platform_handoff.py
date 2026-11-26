from __future__ import annotations

import json
import hashlib
import re
import sys
from pathlib import Path

import pytest

SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from platform_handoff import CONTRACT_PATH, EQUIPMENT_ENV, REQUIRED_CHECKS, evaluate_platform_handoff

DEPLOYED_IMAGE = re.compile(
    r"^\s*image:\s*(korenetsacr\.azurecr\.io/korebank-portal@sha256:[a-f0-9]{64})\s*$",
    re.MULTILINE,
)


def test_contract_preserves_proposed_provider_and_certification_states() -> None:
    document = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))

    assert document["platform"] == "korebank.korenet.cloud"
    assert document["implementationStatus"] == "CORE_VERIFIED_EXTERNALS_PENDING"
    assert set(document["softwareChanges"]["payments"]) == {
        "wise", "applePay", "googlePay", "interac", "venmo", "cashApp", "bankWire"
    }
    assert all(
        value in {"UNKNOWN", "MISSING"}
        for value in document["handoff"]["requiredChecks"].values()
    )
    assert document["softwareChanges"]["evidenceStatus"] == "PARTIALLY_VERIFIED"
    assert '"enabled": true' not in CONTRACT_PATH.read_text(encoding="utf-8")
    assert document["verification"]["status"] == "PARTIALLY_VERIFIED"
    assert set(document["verification"]["verifiedCapabilities"]) == {
        "accounts.read",
        "transactions.read",
        "cards.read",
        "vaults.read",
        "payment-rails.read",
        "fx.read",
        "payment-request.submit-for-review",
        "payroll-readiness.read",
        "pipeline-project.read",
        "platform-handoff.read",
    }
    assert set(document["verification"]["unresolvedExternalEvidence"]) == {
        "provider availability",
        "commercial agreements",
        "security assessment",
        "network and card-scheme certification",
    }


def test_equipment_is_computed_without_promoting_external_checks() -> None:
    environment = {variable: "configured" for variable in EQUIPMENT_ENV.values()}
    result = evaluate_platform_handoff(environment)

    assert result["handoff"]["equipmentReady"] is True
    assert result["handoff"]["productionReady"] is False
    assert result["implementationStatus"] == "CORE_VERIFIED_EXTERNALS_PENDING"
    assert all(item["status"] == "PASS" for item in result["equipment"].values())


def test_missing_equipment_fails_closed() -> None:
    result = evaluate_platform_handoff({})

    assert result["handoff"]["equipmentReady"] is False
    assert result["handoff"]["productionReady"] is False
    assert all(item["status"] == "MISSING" for item in result["equipment"].values())


@pytest.mark.parametrize("defect", [
    "empty-checks", "missing-check", "missing-checks", "invalid-checks",
    "empty-agreements", "missing-agreement", "missing-agreements",
    "duplicate-agreement", "invalid-agreement", "extra-failed-check",
])
def test_incomplete_evidence_cannot_promote_production_ready(tmp_path, defect):
    document = json.loads(CONTRACT_PATH.read_text("utf-8"))
    document["implementationStatus"] = "PRODUCTION_READY"
    checks = document["handoff"]["requiredChecks"]
    for name in checks:
        checks[name] = "PASS"
    agreements = document["agreementSupportMatrix"]
    for agreement in agreements:
        agreement["status"] = "PASS"
    if defect == "empty-checks":
        document["handoff"]["requiredChecks"] = {}
    elif defect == "missing-check":
        checks.pop("networkCertification")
    elif defect == "missing-checks":
        document["handoff"].pop("requiredChecks")
    elif defect == "invalid-checks":
        document["handoff"]["requiredChecks"] = []
    elif defect == "empty-agreements":
        document["agreementSupportMatrix"] = []
    elif defect == "missing-agreement":
        agreements.pop()
    elif defect == "missing-agreements":
        document.pop("agreementSupportMatrix")
    elif defect == "duplicate-agreement":
        agreements.append(dict(agreements[0]))
    elif defect == "invalid-agreement":
        agreements.append(None)
    else:
        checks["additionalReview"] = "MISSING"
    path = tmp_path / "handoff.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    result = evaluate_platform_handoff({
        **{variable: "configured" for variable in EQUIPMENT_ENV.values()},
        "KOREBANK_PLATFORM_HANDOFF_PATH": str(path),
    })
    assert result["handoff"]["productionReady"] is False
    assert result["implementationStatus"] != "PRODUCTION_READY"


def test_pass_labels_without_evidence_cannot_approve_production(tmp_path):
    document = json.loads(CONTRACT_PATH.read_text("utf-8"))
    document["handoff"]["requiredChecks"] = {
        name: "PASS" for name in document["handoff"]["requiredChecks"]
    }
    for agreement in document["agreementSupportMatrix"]:
        agreement["status"] = "PASS"
    path = tmp_path / "handoff.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    result = evaluate_platform_handoff({
        **{variable: "configured" for variable in EQUIPMENT_ENV.values()},
        "KOREBANK_PLATFORM_HANDOFF_PATH": str(path),
    })
    assert result["evidenceCoverageBlockers"]
    assert result["handoff"]["productionReady"] is False


@pytest.fixture()
def evidenced_release(tmp_path):
    document = json.loads(CONTRACT_PATH.read_text("utf-8"))
    artifact = tmp_path / "fixture-receipt.txt"
    artifact.write_text("Synthetic test evidence only", encoding="utf-8")
    receipt = {
        "completedAtUtc": "2026-01-01T00:00:00Z",
        "completedBy": "test-reviewer",
        "releaseId": "test-release",
        "sourceCommit": "a" * 40,
        "imageDigest": "sha256:" + "b" * 64,
        "rolloutRunId": "test-rollout",
        "environment": "production",
        "enabledFeatures": ["accounts.read"],
        "deferredFeatures": [],
        "testReceiptReferences": [artifact.name],
        "privacyBoundaryTestReference": artifact.name,
        "securityApprovalReference": artifact.name,
        "providerCertificationReferences": [artifact.name],
        "evidenceRepositoryReference": "test-evidence",
        "rollbackReference": artifact.name,
        "finalDecision": "APPROVED",
    }
    record = {
        "status": "PASS",
        "reference": artifact.name,
        "sha256": hashlib.sha256(artifact.read_bytes()).hexdigest(),
        "reviewedBy": "test-reviewer",
        "reviewedAtUtc": "2026-01-01T00:00:00Z",
        **{key: receipt[key] for key in ("releaseId", "sourceCommit", "imageDigest")},
    }
    document["completionReceipt"] = receipt
    document["handoff"]["requiredChecks"] = {name: "PASS" for name in REQUIRED_CHECKS}
    document["handoff"]["checkEvidence"] = {name: dict(record) for name in REQUIRED_CHECKS}
    for agreement in document["agreementSupportMatrix"]:
        agreement["status"] = "PASS"
        agreement["evidence"] = {
            name: dict(record)
            for name in agreement["requiredEvidence"] + agreement["supportRequirements"]
        }
    environment = {
        **{variable: "configured" for variable in EQUIPMENT_ENV.values()},
        "KOREBANK_PLATFORM_HANDOFF_PATH": str(tmp_path / "handoff.json"),
        "KOREBANK_EVIDENCE_ROOT": str(tmp_path),
        "KOREBANK_RELEASE_COMMIT": receipt["sourceCommit"],
        "KOREBANK_RELEASE_IMAGE_DIGEST": receipt["imageDigest"],
    }
    return document, environment, artifact


def _evaluate_release(document, environment):
    Path(environment["KOREBANK_PLATFORM_HANDOFF_PATH"]).write_text(json.dumps(document), encoding="utf-8")
    return evaluate_platform_handoff(environment)


def test_reviewed_release_bound_artifacts_allow_readiness(evidenced_release):
    document, environment, _ = evidenced_release
    result = _evaluate_release(document, environment)
    assert result["evidenceCoverageBlockers"] == []
    assert result["handoff"]["productionReady"] is True
    assert result["implementationStatus"] == "PRODUCTION_READY"


@pytest.mark.parametrize("defect", [
    "tampered", "missing-artifact", "traversal", "absolute-path", "missing-root",
    "wrong-release", "wrong-runtime", "missing-reviewer", "future-review",
    "missing-privacy", "missing-recovery", "missing-support", "missing-receipt",
    "missing-approval", "missing-rollback", "invalid-hash", "extra-check",
    "weakened-agreement", "invalid-agreement-requirements", "unverified-receipt-reference",
])
def test_invalid_release_evidence_fails_closed(evidenced_release, defect):
    document, environment, artifact = evidenced_release
    record = document["handoff"]["checkEvidence"]["employeePrivacy"]
    if defect == "tampered":
        artifact.write_text("Changed", encoding="utf-8")
    elif defect == "missing-artifact":
        artifact.unlink()
    elif defect == "traversal":
        (artifact.parent.parent / "outside.txt").write_bytes(artifact.read_bytes())
        record["reference"] = "../outside.txt"
    elif defect == "absolute-path":
        record["reference"] = str(artifact)
    elif defect == "missing-root":
        environment.pop("KOREBANK_EVIDENCE_ROOT")
    elif defect == "wrong-release":
        record["imageDigest"] = "sha256:" + "c" * 64
    elif defect == "wrong-runtime":
        environment["KOREBANK_RELEASE_COMMIT"] = "c" * 40
    elif defect == "missing-reviewer":
        record["reviewedBy"] = " "
    elif defect == "future-review":
        record["reviewedAtUtc"] = "2999-01-01T00:00:00Z"
    elif defect == "missing-privacy":
        document["handoff"]["requiredChecks"].pop("employeePrivacy")
    elif defect == "missing-recovery":
        document["handoff"]["checkEvidence"].pop("disasterRecovery")
    elif defect == "missing-support":
        agreement = document["agreementSupportMatrix"][0]
        agreement["evidence"].pop(agreement["supportRequirements"][0])
    elif defect == "missing-receipt":
        document.pop("completionReceipt")
    elif defect == "missing-approval":
        document["completionReceipt"]["finalDecision"] = "PENDING"
    elif defect == "missing-rollback":
        document["completionReceipt"].pop("rollbackReference")
    elif defect == "invalid-hash":
        record["sha256"] = "not-a-hash"
    elif defect == "weakened-agreement":
        document["agreementSupportMatrix"][0]["requiredEvidence"].pop()
    elif defect == "invalid-agreement-requirements":
        document["agreementSupportMatrix"][0]["supportRequirements"] = None
    elif defect == "unverified-receipt-reference":
        document["completionReceipt"]["privacyBoundaryTestReference"] = "not-validated.txt"
    else:
        document["handoff"]["requiredChecks"]["additionalReview"] = "PASS"
    result = _evaluate_release(document, environment)
    assert result["handoff"]["productionReady"] is False
    assert result["evidenceCoverageBlockers"]


def test_agreement_support_matrix_is_actionable_and_fail_closed() -> None:
    result = evaluate_platform_handoff(
        {variable: "configured" for variable in EQUIPMENT_ENV.values()}
    )
    agreements = result["agreementSupportMatrix"]

    assert {item["id"] for item in agreements} == {
        "AGR-PAYMENT-PROVIDERS",
        "AGR-WIRE-SWIFT",
        "AGR-CARD-SCHEMES",
        "AGR-FX-CUSTODY",
        "AGR-SECURITY-OPERATIONS",
    }
    assert all(item["status"] == "MISSING" for item in agreements)
    assert all(item["requiredEvidence"] for item in agreements)
    assert all(item["supportRequirements"] for item in agreements)
    assert all(item["requiredReview"] for item in agreements)
    assert result["agreementSupport"] == {
        "total": 5,
        "passed": 0,
        "pending": 5,
        "blockers": [item["id"] for item in agreements],
    }
    assert result["handoff"]["productionReady"] is False


def test_configured_contract_path_is_used(tmp_path: Path) -> None:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    contract["platform"] = "configured.example"
    configured_path = tmp_path / "handoff.json"
    configured_path.write_text(json.dumps(contract), encoding="utf-8")
    environment = {
        **{variable: "configured" for variable in EQUIPMENT_ENV.values()},
        "KOREBANK_PLATFORM_HANDOFF_PATH": str(configured_path),
    }

    result = evaluate_platform_handoff(environment)

    assert result["platform"] == "configured.example"


def test_portal_exposes_authenticated_handoff_panel_and_api() -> None:
    source = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")

    navigation = (Path(__file__).resolve().parents[1] / "banking_navigation.py").read_text(encoding="utf-8")
    assert 'Destination("System", "System", "/platform-readiness", "platform_readiness")' in navigation
    assert '"api_platform_handoff": "System"' in navigation
    assert '@app.route("/platform-readiness")\n@require_auth' in source
    assert '@app.route("/api/v1/platform-handoff")\n@require_auth' in source
    assert '"platform-handoff.read"' in source
    assert "color:#28463b" in source
    assert "Agreement Support Pending" in source


def test_contract_path_matches_container_configuration() -> None:
    manifest = (Path(__file__).resolve().parents[1] / "k8s.yaml").read_text(
        encoding="utf-8"
    )

    assert 'name: KOREBANK_PLATFORM_HANDOFF_PATH' in manifest
    assert 'value: "/app/platform_handoff.v1.json"' in manifest


def test_release_attestation_matches_deployed_digest() -> None:
    """The attestation drifted from the deployed pin once; this binds them."""
    manifest = (SERVICE_ROOT / "k8s.yaml").read_text(encoding="utf-8")
    pinned = DEPLOYED_IMAGE.findall(manifest)
    assert len(pinned) == 1, "k8s.yaml must pin exactly one immutable portal digest"

    release = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))["verification"][
        "release"
    ]

    assert pinned[0].endswith("@" + release["imageDigest"])
    assert re.fullmatch(r"[a-f0-9]{40}", release["sourceCommit"])
    assert re.fullmatch(r"[a-z0-9]+", release["acrBuildId"])
    # A GitHub Actions run id, or the correlation id when the governed runbook rolled it.
    assert re.fullmatch(
        r"[0-9]+|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
        release["rolloutRunId"],
    )
