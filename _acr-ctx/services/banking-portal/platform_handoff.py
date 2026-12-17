from __future__ import annotations

import json
import os
import hashlib
import re
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_CONTRACT_PATH = Path(__file__).with_name("platform_handoff.v1.json")
CONTRACT_PATH = Path(os.getenv("KOREBANK_PLATFORM_HANDOFF_PATH", DEFAULT_CONTRACT_PATH))
EQUIPMENT_ENV = {
    "apiGateway": "KORENET_API_URL",
    "bankingModule": "BANKING_MODULE_URL",
    "workloadIdentity": "AZURE_FEDERATED_TOKEN_FILE",
    "eventBus": "SERVICE_BUS_CONNECTION_STRING",
    "teamsAlerts": "TEAMS_WEBHOOK_URL",
    "portalAuthentication": "AUTH_SESSION_SECRET",
}
REQUIRED_CHECKS = frozenset({
    "providerAvailability", "commercialAgreements", "securityAssessment",
    "networkCertification", "kycGoLive", "productionReadiness",
    "employeePrivacy", "activationEligibility", "functionalAcceptance",
    "operationsSupport", "disasterRecovery", "rollbackValidation",
})
REQUIRED_AGREEMENTS = frozenset({
    "AGR-PAYMENT-PROVIDERS", "AGR-WIRE-SWIFT", "AGR-CARD-SCHEMES",
    "AGR-FX-CUSTODY", "AGR-SECURITY-OPERATIONS",
})
REQUIRED_AGREEMENT_EVIDENCE = {
    item["id"]: frozenset(item["requiredEvidence"] + item["supportRequirements"])
    for item in json.loads(DEFAULT_CONTRACT_PATH.read_text(encoding="utf-8"))["agreementSupportMatrix"]
}


def _utc_timestamp(value: object) -> bool:
    if not isinstance(value, str) or not value.endswith("Z"):
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed <= datetime.now(timezone.utc)


def _completion_valid(receipt: object, env: dict[str, str]) -> bool:
    if not isinstance(receipt, dict):
        return False
    text_fields = (
        "completedBy", "releaseId", "rolloutRunId", "privacyBoundaryTestReference",
        "securityApprovalReference", "evidenceRepositoryReference", "rollbackReference",
    )
    if any(not isinstance(receipt.get(key), str) or not receipt[key].strip() for key in text_fields):
        return False
    for key in ("enabledFeatures", "testReceiptReferences", "providerCertificationReferences"):
        values = receipt.get(key)
        if not isinstance(values, list) or not values or any(
            not isinstance(value, str) or not value.strip() for value in values
        ):
            return False
    deferred = receipt.get("deferredFeatures")
    return (
        isinstance(deferred, list)
        and all(isinstance(value, str) and value.strip() for value in deferred)
        and _utc_timestamp(receipt.get("completedAtUtc"))
        and receipt.get("environment") == "production"
        and receipt.get("finalDecision") == "APPROVED"
        and bool(re.fullmatch(r"[a-f0-9]{40}", str(receipt.get("sourceCommit", ""))))
        and bool(re.fullmatch(r"sha256:[a-f0-9]{64}", str(receipt.get("imageDigest", ""))))
        and receipt.get("sourceCommit") == env.get("KOREBANK_RELEASE_COMMIT")
        and receipt.get("imageDigest") == env.get("KOREBANK_RELEASE_IMAGE_DIGEST")
    )


def _evidence_valid(record: object, receipt: dict, root: Path | None) -> bool:
    if root is None or not isinstance(record, dict):
        return False
    if record.get("status") != "PASS" or not _utc_timestamp(record.get("reviewedAtUtc")):
        return False
    if not isinstance(record.get("reviewedBy"), str) or not record["reviewedBy"].strip():
        return False
    if any(record.get(key) != receipt.get(key) for key in ("releaseId", "sourceCommit", "imageDigest")):
        return False
    reference = record.get("reference")
    digest = record.get("sha256")
    if not isinstance(reference, str) or not reference.strip() or not isinstance(digest, str):
        return False
    if not re.fullmatch(r"[a-f0-9]{64}", digest) or Path(reference).is_absolute():
        return False
    artifact = (root / reference).resolve()
    if not artifact.is_relative_to(root) or not artifact.is_file():
        return False
    with artifact.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == digest


def evaluate_platform_handoff(environment: dict[str, str] | None = None) -> dict:
    env = environment if environment is not None else os.environ
    contract_path = Path(env.get("KOREBANK_PLATFORM_HANDOFF_PATH", CONTRACT_PATH))
    document = json.loads(contract_path.read_text(encoding="utf-8"))
    result = deepcopy(document)
    equipment = {
        name: {
            "status": "PASS" if bool(env.get(variable, "").strip()) else "MISSING",
            "configuration": variable,
            "evidence": "configured" if bool(env.get(variable, "").strip()) else "not_configured",
        }
        for name, variable in EQUIPMENT_ENV.items()
    }
    checks = result["handoff"].get("requiredChecks")
    raw_agreements = result.get("agreementSupportMatrix")
    agreements = raw_agreements if isinstance(raw_agreements, list) else []
    agreement_ids = [
        item.get("id") for item in agreements
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    ]
    coverage_blockers = []
    if not isinstance(checks, dict) or not REQUIRED_CHECKS.issubset(checks):
        coverage_blockers.append("REQUIRED_CHECK_COVERAGE_INCOMPLETE")
    raw_receipt = result.get("completionReceipt")
    receipt = raw_receipt if isinstance(raw_receipt, dict) else {}
    if not _completion_valid(raw_receipt, env):
        coverage_blockers.append("RELEASE_COMPLETION_RECEIPT_INVALID")
    root_value = env.get("KOREBANK_EVIDENCE_ROOT", "").strip()
    evidence_root = Path(root_value).resolve() if root_value else None
    evidence = result["handoff"].get("checkEvidence")
    if not isinstance(evidence, dict):
        evidence = {}
    check_names = REQUIRED_CHECKS | (set(checks) if isinstance(checks, dict) else set())
    validated_references = set()
    for name in sorted(check_names):
        if not _evidence_valid(evidence.get(name), receipt, evidence_root):
            coverage_blockers.append(f"CHECK_EVIDENCE_INVALID:{name}")
        else:
            validated_references.add(evidence[name]["reference"])
    if (
        not isinstance(raw_agreements, list)
        or len(agreement_ids) != len(agreements)
        or len(set(agreement_ids)) != len(agreement_ids)
        or not REQUIRED_AGREEMENTS.issubset(agreement_ids)
    ):
        coverage_blockers.append("REQUIRED_AGREEMENT_COVERAGE_INVALID")
    agreement_blockers = [
        item.get("id", "INVALID_AGREEMENT") if isinstance(item, dict) else "INVALID_AGREEMENT"
        for item in agreements if not isinstance(item, dict) or item.get("status") != "PASS"
    ]
    for agreement in agreements:
        if not isinstance(agreement, dict) or agreement.get("status") != "PASS":
            continue
        records = agreement.get("evidence")
        evidence_names = agreement.get("requiredEvidence")
        support_names = agreement.get("supportRequirements")
        valid_names = (
            isinstance(evidence_names, list) and isinstance(support_names, list)
            and all(isinstance(name, str) and name.strip() for name in evidence_names + support_names)
        )
        supplied = set(evidence_names + support_names) if valid_names else set()
        required = REQUIRED_AGREEMENT_EVIDENCE.get(agreement.get("id"), frozenset()) | supplied
        if (
            not valid_names or not required or not required.issubset(supplied)
            or not isinstance(records, dict)
            or any(not _evidence_valid(records.get(name), receipt, evidence_root) for name in required)
        ):
            agreement_blockers.append(agreement.get("id", "INVALID_AGREEMENT"))
            coverage_blockers.append(f"AGREEMENT_EVIDENCE_INVALID:{agreement.get('id', 'INVALID_AGREEMENT')}")
        else:
            validated_references.update(records[name]["reference"] for name in required)
    if _completion_valid(raw_receipt, env):
        references = receipt["testReceiptReferences"] + receipt["providerCertificationReferences"]
        references += [receipt[key] for key in (
            "privacyBoundaryTestReference", "securityApprovalReference", "rollbackReference",
        )]
        if not set(references).issubset(validated_references):
            coverage_blockers.append("COMPLETION_EVIDENCE_REFERENCE_INVALID")
    result["evidenceCoverageBlockers"] = coverage_blockers
    result["equipment"] = equipment
    result["agreementSupport"] = {
        "total": len(agreements),
        "passed": len(agreements) - len(agreement_blockers),
        "pending": len(agreement_blockers),
        "blockers": agreement_blockers,
    }
    result["handoff"]["equipmentReady"] = all(
        item["status"] == "PASS" for item in equipment.values()
    )
    result["handoff"]["productionReady"] = (
        result["handoff"]["equipmentReady"]
        and not coverage_blockers
        and all(value == "PASS" for value in checks.values())
        and not agreement_blockers
    )
    result["implementationStatus"] = (
        "PRODUCTION_READY"
        if result["handoff"]["productionReady"]
        else (
            "EXTERNAL_EVIDENCE_PENDING"
            if document["implementationStatus"] == "PRODUCTION_READY"
            else document["implementationStatus"]
        )
    )
    return result