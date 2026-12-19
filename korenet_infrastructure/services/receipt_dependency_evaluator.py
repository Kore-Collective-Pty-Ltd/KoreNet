"""Fail-closed evaluator for the Release 777 receipt dependency matrix."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping


REPO_ROOT = Path(__file__).resolve().parents[2]
MATRIX_PATH = (
    REPO_ROOT
    / "config"
    / "evidence"
    / "korenet-sas-evidencepac-receipt-dependencies.json"
)
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def load_matrix(path: Path = MATRIX_PATH) -> Dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Receipt dependency matrix missing: {path}")
    matrix = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(matrix, dict):
        raise ValueError("Receipt dependency matrix must be a JSON object")
    if matrix.get("matrixId") != "korenet.sas.evidencepac.receipt-dependencies":
        raise ValueError("Unrecognized receipt dependency matrixId")
    return matrix


def _receipt_mapping(receipts: Mapping[str, Any] | Iterable[Any]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    if isinstance(receipts, Mapping):
        for receipt_type, receipt in receipts.items():
            if isinstance(receipt, Mapping):
                result[str(receipt_type).upper()] = dict(receipt)
            elif isinstance(receipt, list):
                result[str(receipt_type).upper()] = receipt
        return result
    if isinstance(receipts, (list, tuple)):
        for receipt in receipts:
            if not isinstance(receipt, Mapping):
                continue
            receipt_type = str(receipt.get("receiptType") or "").upper()
            if receipt_type:
                if receipt_type in result:
                    raise ValueError(f"Conflicting duplicate receiptType: {receipt_type}")
                result[receipt_type] = dict(receipt)
    return result


def _validate_receipt(
    receipt_type: str,
    receipt: Any,
    matrix: Mapping[str, Any],
) -> tuple[bool, list[str]]:
    type_rules = (matrix.get("receiptTypes") or {}).get(receipt_type)
    if not isinstance(type_rules, Mapping):
        return False, ["UNKNOWN_RECEIPT_TYPE"]
    if not isinstance(receipt, Mapping):
        return False, ["MISSING_RECEIPT"]

    validation = matrix.get("receiptValidation") or {}
    required_fields = validation.get("requiredFields") or []
    missing = [field for field in required_fields if field not in receipt]
    if missing:
        return False, [f"MISSING_FIELD:{field}" for field in missing]

    constraints = validation.get("constraints") or {}
    reasons: list[str] = []
    if receipt.get("releaseClass") != constraints.get("releaseClass"):
        reasons.append("RELEASE_CLASS_MISMATCH")
    if receipt.get("status") != type_rules.get("statusRequired"):
        reasons.append("STATUS_NOT_PASS")
    if receipt.get("synthetic") is not False:
        reasons.append("SYNTHETIC_OR_UNDECLARED")
    if receipt.get("revoked") is not False:
        reasons.append("REVOKED")
    if receipt.get("runtimeMatch") is not True:
        reasons.append("RUNTIME_MATCH_FALSE")
    if receipt.get("conflictFree") is not True:
        reasons.append("CONFLICT_NOT_FREE")

    digest = str(receipt.get("evidenceDigest") or "").lower()
    if not SHA256.fullmatch(digest):
        reasons.append("INVALID_EVIDENCE_DIGEST")
    prefix = type_rules.get("idPrefix")
    receipt_id = str(receipt.get("receiptId") or "")
    if prefix and not receipt_id.startswith(str(prefix)):
        reasons.append("INVALID_RECEIPT_ID_PREFIX")

    correlation_id = str(receipt.get("correlationId") or "")
    try:
        uuid.UUID(correlation_id)
    except (TypeError, ValueError):
        reasons.append("INVALID_CORRELATION_ID")

    if not isinstance(receipt.get("observedAt"), str) or not receipt["observedAt"].strip():
        reasons.append("MISSING_OBSERVED_AT")
    return not reasons, reasons


def evaluate_receipt_dependencies(
    *,
    function_name: str,
    receipts: Mapping[str, Any] | Iterable[Any],
    runtime_digest: str | None = None,
    config_digest: str | None = None,
    correlation_id: str | None = None,
) -> Dict[str, Any]:
    matrix = load_matrix()
    functions = matrix.get("functions") or {}
    function = functions.get(function_name)
    if not isinstance(function, Mapping):
        return {
            "status": "HOLD",
            "decision": "HOLD",
            "matrixId": matrix["matrixId"],
            "function": function_name,
            "blockingReasons": ["UNKNOWN_FUNCTION"],
            "executionAuthorized": False,
        }

    supplied = _receipt_mapping(receipts)
    required = list(function.get("requires") or [])
    required_functions = list(function.get("requiresFunctions") or [])

    findings: Dict[str, Dict[str, Any]] = {}
    missing: list[str] = []
    invalid: list[str] = []
    for receipt_type in required:
        receipt = supplied.get(receipt_type)
        if receipt is None:
            missing.append(receipt_type)
            findings[receipt_type] = {"status": "HOLD", "reasons": ["MISSING_RECEIPT"]}
            continue
        valid, reasons = _validate_receipt(receipt_type, receipt, matrix)
        findings[receipt_type] = {
            "status": "PASS" if valid else "HOLD",
            "reasons": [] if valid else reasons,
        }
        if not valid:
            invalid.append(receipt_type)

    function_findings: Dict[str, Dict[str, Any]] = {}
    for dependency in required_functions:
        function_findings[dependency] = evaluate_receipt_dependencies(
            function_name=dependency,
            receipts=receipts,
            runtime_digest=runtime_digest,
            config_digest=config_digest,
            correlation_id=correlation_id,
        )

    digest_reasons: list[str] = []
    if "RUNTIME_DIGEST" in required:
        if not runtime_digest or not SHA256.fullmatch(runtime_digest.lower()):
            digest_reasons.append("MISSING_OR_INVALID_RUNTIME_DIGEST")
    if "CONFIG_DIGEST" in required:
        if not config_digest or not SHA256.fullmatch(config_digest.lower()):
            digest_reasons.append("MISSING_OR_INVALID_CONFIG_DIGEST")
    if "RUNTIME_HANDLER" in required:
        handler = supplied.get("RUNTIME_HANDLER")
        if not isinstance(handler, Mapping) or handler.get("status") != "PASS":
            digest_reasons.append("RUNTIME_HANDLER_NOT_VERIFIED")

    dependency_failures = [
        name
        for name, result in function_findings.items()
        if result.get("status") != "PASS"
    ]
    blockers = []
    blockers.extend(f"MISSING_RECEIPT:{item}" for item in missing)
    blockers.extend(f"INVALID_RECEIPT:{item}" for item in invalid)
    blockers.extend(digest_reasons)
    blockers.extend(
        f"FUNCTION_HOLD:{item}" for item in dependency_failures
    )

    status = "HOLD" if blockers else "PASS"
    return {
        "status": status,
        "decision": status,
        "matrixId": matrix["matrixId"],
        "releaseClass": matrix["releaseClass"],
        "function": function_name,
        "correlationId": correlation_id,
        "evidenceDigest": hashlib.sha256(
            json.dumps(
                {
                    "function": function_name,
                    "receiptTypes": sorted(supplied),
                    "runtimeDigest": runtime_digest,
                    "configDigest": config_digest,
                    "correlationId": correlation_id,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest(),
        "receiptFindings": findings,
        "functionFindings": function_findings,
        "blockingReasons": blockers,
        "onPass": list(function.get("onPass") or []),
        "onFail": function.get("onFail"),
        "executionAuthorized": status == "PASS",
        "synthetic": False,
        "runtimeMatch": status == "PASS",
        "conflictFree": status == "PASS",
    }
