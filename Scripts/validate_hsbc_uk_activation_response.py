"""Validate HSBC officer responses against a pending Kore/NEM onboarding package."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REQUIRED_RESPONSE_FIELDS = {
    "entityCode",
    "applicationId",
    "bankApplicationReference",
    "accountIdentifier",
    "officerApprovalReference",
    "apiOnboardingReference",
    "activationEffectiveDate",
    "evidenceFile",
    "evidenceSha256",
}
PLACEHOLDER_PATTERN = re.compile(
    r"(?i)^(?:test|demo|sample|fixture|synthetic|placeholder|replace[_ -]?me|xxx|null|none)"
)
SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def _canonical_package_hash(package: dict[str, Any]) -> str:
    unsigned = {key: value for key, value in package.items() if key != "sha256"}
    return hashlib.sha256(
        json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _verify_package_integrity(package: dict[str, Any]) -> str:
    declared = str(package.get("sha256", "")).strip().lower()
    if not SHA256_PATTERN.fullmatch(declared):
        raise ValueError("Onboarding package sha256 is invalid")
    actual = _canonical_package_hash(package)
    if actual != declared:
        raise ValueError("Onboarding package content hash does not match")
    return actual


def _require_bank_value(response: dict[str, Any], field: str, entity_code: str) -> str:
    value = str(response.get(field, "")).strip()
    if not value or PLACEHOLDER_PATTERN.match(value):
        raise ValueError(f"{entity_code} has no valid {field}")
    return value


def _verify_evidence(
    evidence_root: Path, evidence_file: str, expected_sha256: str, entity_code: str
) -> str:
    root = evidence_root.resolve()
    candidate = (root / evidence_file).resolve()
    try:
        relative = candidate.relative_to(root)
    except ValueError as error:
        raise ValueError(
            f"{entity_code} evidenceFile escapes evidence directory"
        ) from error
    if not candidate.is_file():
        raise ValueError(f"{entity_code} evidenceFile does not exist")
    evidence_bytes = candidate.read_bytes()
    if not evidence_bytes:
        raise ValueError(f"{entity_code} evidenceFile is empty")
    actual_sha256 = hashlib.sha256(evidence_bytes).hexdigest()
    if actual_sha256 != expected_sha256:
        raise ValueError(f"{entity_code} evidence file hash does not match")
    return relative.as_posix()


def validate_response(
    package: dict[str, Any], response: dict[str, Any], evidence_root: Path
) -> dict[str, Any]:
    verified_package_hash = _verify_package_integrity(package)
    if package.get("status") != "PENDING_BANK_ACTIVATION":
        raise ValueError("Onboarding package is not pending bank activation")
    if response.get("sourceChannel") != "HSBC_SECURE_CHANNEL":
        raise ValueError("HSBC response must come through the declared secure channel")
    if response.get("packageId") != package.get("packageId"):
        raise ValueError("HSBC response packageId does not match")
    if response.get("packageSha256") != verified_package_hash:
        raise ValueError("HSBC response package hash does not match")
    if response.get("correlationId") != package.get("correlationId"):
        raise ValueError("HSBC response correlationId does not match")

    applications = {
        item["applicant"]["entity_code"]: item for item in package["applications"]
    }
    responses = response.get("responses")
    if not isinstance(responses, list) or len(responses) != len(applications):
        raise ValueError("HSBC response must contain one response per application")

    bindings: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in responses:
        if not isinstance(item, dict) or not REQUIRED_RESPONSE_FIELDS.issubset(item):
            raise ValueError("HSBC response item is incomplete")
        entity_code = str(item["entityCode"]).strip().upper()
        if entity_code not in applications or entity_code in seen:
            raise ValueError(f"Unexpected or duplicate entity response: {entity_code}")
        application = applications[entity_code]
        if item["applicationId"] != application["applicationId"]:
            raise ValueError(f"{entity_code} applicationId does not match")

        evidence_sha256 = str(item["evidenceSha256"]).strip().lower()
        if not SHA256_PATTERN.fullmatch(evidence_sha256):
            raise ValueError(f"{entity_code} evidenceSha256 is invalid")
        evidence_file = _require_bank_value(item, "evidenceFile", entity_code)
        verified_evidence_file = _verify_evidence(
            evidence_root, evidence_file, evidence_sha256, entity_code
        )

        activation_effective_date = _require_bank_value(
            item, "activationEffectiveDate", entity_code
        )
        if not ISO_DATE_PATTERN.fullmatch(activation_effective_date):
            raise ValueError(
                f"{entity_code} activationEffectiveDate is not ISO YYYY-MM-DD"
            )
        try:
            datetime.strptime(activation_effective_date, "%Y-%m-%d")
        except ValueError as error:
            raise ValueError(
                f"{entity_code} activationEffectiveDate is not a valid calendar date"
            ) from error

        bindings.append(
            {
                "entityCode": entity_code,
                "applicationId": application["applicationId"],
                "bankApplicationReference": _require_bank_value(
                    item, "bankApplicationReference", entity_code
                ),
                "accountIdentifier": _require_bank_value(
                    item, "accountIdentifier", entity_code
                ),
                "officerApprovalReference": _require_bank_value(
                    item, "officerApprovalReference", entity_code
                ),
                "apiOnboardingReference": _require_bank_value(
                    item, "apiOnboardingReference", entity_code
                ),
                "activationEffectiveDate": activation_effective_date,
                "evidenceFile": verified_evidence_file,
                "evidenceSha256": evidence_sha256,
                "topologyStateBefore": application["koreNetTopology"]["state"],
                "internalValuesPreserved": application["koreNetTopology"][
                    "existingInternalValuesPreserved"
                ],
            }
        )
        seen.add(entity_code)

    result = {
        "packageId": package["packageId"],
        "packageSha256": verified_package_hash,
        "correlationId": package["correlationId"],
        "causationId": package["correlationId"],
        "timestampUtc": _utcnow(),
        "eventType": "bank.account.activation.response.preflight.passed",
        "status": "BANK_RESPONSE_RECEIVED_PENDING_VERIFICATION",
        "bindings": bindings,
        "nextRequiredActions": [
            "VERIFY_HSBC_RESPONSE_PROVENANCE",
            "RETRIEVE_FIRST_BANK_STATEMENT",
            "RECONCILE_INTERNAL_VALUES",
            "PREPARE_GOVERNED_TOPOLOGY_BINDING",
        ],
        "financialStateMutated": False,
    }
    result["sha256"] = hashlib.sha256(
        json.dumps(result, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--response", type=Path, required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    try:
        package = _read_json(args.package)
        result = validate_response(
            package, _read_json(args.response), args.evidence_dir
        )
    except (OSError, json.JSONDecodeError, ValueError, KeyError, TypeError) as error:
        correlation_id = None
        try:
            correlation_id = package.get("correlationId")
        except UnboundLocalError:
            pass
        print(
            json.dumps(
                {
                    "status": "REJECTED",
                    "eventType": "bank.account.activation.response.preflight.rejected",
                    "timestampUtc": _utcnow(),
                    "correlationId": correlation_id,
                    "reason": str(error),
                    "financialStateMutated": False,
                    "outputCreated": False,
                }
            ),
            file=sys.stderr,
        )
        return 2
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "status": result["status"],
                "entities": [item["entityCode"] for item in result["bindings"]],
                "financialStateMutated": result["financialStateMutated"],
                "output": str(args.output),
                "sha256": result["sha256"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
