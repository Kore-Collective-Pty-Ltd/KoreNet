"""Fail-closed evaluator for the Release 777 receipt dependency matrix."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping

from korenet_infrastructure.engines.lick_engine import LICKEngine

REPO_ROOT = Path(__file__).resolve().parents[2]
MATRIX_PATH = (
    REPO_ROOT
    / "config"
    / "evidence"
    / "korenet-sas-evidencepac-receipt-dependencies.json"
)
RECEIPTS_PATH = REPO_ROOT / "config" / "evidence" / "receipts"
MAX_RECEIPT_BYTES = 1_048_576
MAX_DISCOVERED_RECEIPTS = 500
SHA256_LENGTH = 64


def load_matrix(path: Path = MATRIX_PATH) -> Dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Receipt dependency matrix missing: {path}")
    matrix = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(matrix, dict):
        raise ValueError("Receipt dependency matrix must be a JSON object")
    if matrix.get("matrixId") != "korenet.sas.evidencepac.receipt-dependencies":
        raise ValueError("Unrecognized receipt dependency matrixId")
    if not isinstance(matrix.get("functions"), dict) or not matrix["functions"]:
        raise ValueError("Receipt dependency matrix has no functions")
    if not isinstance(matrix.get("receiptTypes"), dict):
        raise ValueError("Receipt dependency matrix has no receiptTypes")
    return matrix


def discover_receipts(
    receipt_dir: Path = RECEIPTS_PATH,
) -> tuple[list[Dict[str, Any]], list[str]]:
    """Read only bounded JSON receipt files from the server-owned evidence directory."""
    if not receipt_dir.exists():
        return [], []
    if receipt_dir.is_symlink() or not receipt_dir.is_dir():
        return [], ["INVALID_RECEIPT_DIRECTORY"]

    root = receipt_dir.resolve(strict=True)
    receipts: list[Dict[str, Any]] = []
    issues: list[str] = []
    files = sorted(receipt_dir.glob("*.json"))
    if len(files) > MAX_DISCOVERED_RECEIPTS:
        return [], ["RECEIPT_DISCOVERY_LIMIT_EXCEEDED"]

    for path in files:
        try:
            if path.is_symlink() or not path.is_file():
                issues.append("INVALID_DISCOVERED_RECEIPT_FILE")
                continue
            resolved = path.resolve(strict=True)
            if (
                not resolved.is_relative_to(root)
                or resolved.stat().st_size > MAX_RECEIPT_BYTES
            ):
                issues.append("INVALID_DISCOVERED_RECEIPT_FILE")
                continue
            receipt = json.loads(resolved.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            issues.append("INVALID_DISCOVERED_RECEIPT_FILE")
            continue
        if not isinstance(receipt, Mapping):
            issues.append("INVALID_DISCOVERED_RECEIPT_FILE")
            continue
        receipts.append(dict(receipt))
    return receipts, issues


def _sha256_json(value: Any) -> str:
    encoded = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _is_sha256(value: Any) -> bool:
    if not isinstance(value, str) or len(value) != SHA256_LENGTH:
        return False
    try:
        int(value, 16)
    except ValueError:
        return False
    return True


def _receipt_mapping(
    receipts: Mapping[str, Any] | Iterable[Any],
) -> tuple[Dict[str, list[Dict[str, Any]]], list[str]]:
    grouped: Dict[str, list[Dict[str, Any]]] = {}
    issues: list[str] = []

    def add(receipt_type: Any, receipt: Any) -> None:
        if not isinstance(receipt_type, str) or not receipt_type.strip():
            issues.append("MALFORMED_RECEIPT_ENTRY")
            return
        if not isinstance(receipt, Mapping):
            issues.append("MALFORMED_RECEIPT_ENTRY")
            return
        grouped.setdefault(receipt_type.upper(), []).append(dict(receipt))

    if isinstance(receipts, Mapping):
        for receipt_type, receipt in receipts.items():
            if isinstance(receipt, list):
                for item in receipt:
                    add(receipt_type, item)
            else:
                add(receipt_type, receipt)
    elif isinstance(receipts, (list, tuple)):
        for receipt in receipts:
            if not isinstance(receipt, Mapping):
                issues.append("MALFORMED_RECEIPT_ENTRY")
                continue
            add(receipt.get("receiptType"), receipt)
    else:
        issues.append("MALFORMED_RECEIPT_COLLECTION")
    return grouped, issues


def _validate_receipt(
    receipt_type: str,
    receipt: Mapping[str, Any],
    matrix: Mapping[str, Any],
    *,
    expected_correlation_id: str | None,
    now: datetime,
    runtime_digest: str | None,
    config_digest: str | None,
) -> list[str]:
    type_rules = (matrix.get("receiptTypes") or {}).get(receipt_type)
    if not isinstance(type_rules, Mapping):
        return ["UNKNOWN_RECEIPT_TYPE"]

    validation = matrix.get("receiptValidation") or {}
    required_fields = list(validation.get("requiredFields") or [])
    reasons = [
        f"MISSING_FIELD:{field}" for field in required_fields if field not in receipt
    ]
    if reasons:
        return reasons

    constraints = validation.get("constraints") or {}
    if receipt.get("receiptType") != receipt_type:
        reasons.append("RECEIPT_TYPE_MISMATCH")
    if receipt.get("releaseClass") != constraints.get("releaseClass"):
        reasons.append("RELEASE_CLASS_MISMATCH")
    if receipt.get("status") != type_rules.get("statusRequired"):
        reasons.append("STATUS_NOT_PASS")
    if receipt.get("synthetic") is not False:
        reasons.append("SYNTHETIC_OR_UNDECLARED")
    if receipt.get("revoked") is not False:
        reasons.append("REVOKED_OR_UNDECLARED")
    if receipt.get("runtimeMatch") is not True:
        reasons.append("RUNTIME_MATCH_FALSE")
    if receipt.get("conflictFree") is not True:
        reasons.append("CONFLICT_NOT_FREE")
    if not isinstance(receipt.get("issuer"), str) or not receipt["issuer"].strip():
        reasons.append("MISSING_ISSUER")

    correlation_id = receipt.get("correlationId")
    try:
        uuid.UUID(str(correlation_id))
    except (TypeError, ValueError):
        reasons.append("INVALID_CORRELATION_ID")
    if expected_correlation_id and correlation_id != expected_correlation_id:
        reasons.append("CORRELATION_ID_MISMATCH")

    observed_at = receipt.get("observedAt")
    try:
        if not isinstance(observed_at, str):
            raise ValueError
        observed = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
        if observed.tzinfo is None:
            raise ValueError
        age_seconds = (now - observed.astimezone(timezone.utc)).total_seconds()
        max_age = int(validation.get("maxReceiptAgeSeconds", 0))
        if age_seconds < -int(validation.get("maxFutureSkewSeconds", 30)):
            reasons.append("OBSERVED_AT_IN_FUTURE")
        elif max_age <= 0 or age_seconds > max_age:
            reasons.append("RECEIPT_STALE")
    except (TypeError, ValueError, OverflowError):
        reasons.append("INVALID_OBSERVED_AT")

    evidence = receipt.get("evidence")
    digest = receipt.get("evidenceDigest")
    if not isinstance(evidence, Mapping) or not _is_sha256(digest):
        reasons.append("INVALID_EVIDENCE_DIGEST")
    else:
        try:
            if _sha256_json(evidence) != digest.lower():
                reasons.append("EVIDENCE_DIGEST_MISMATCH")
        except (TypeError, ValueError):
            reasons.append("INVALID_EVIDENCE_PAYLOAD")

    prefix = type_rules.get("idPrefix")
    receipt_id = receipt.get("receiptId")
    if not isinstance(receipt_id, str) or not receipt_id.strip():
        reasons.append("MISSING_RECEIPT_ID")
    elif prefix and not receipt_id.startswith(str(prefix)):
        reasons.append("INVALID_RECEIPT_ID_PREFIX")

    signature = receipt.get("signature")
    if not isinstance(signature, Mapping):
        reasons.append("MISSING_LICK_SIGNATURE")
    else:
        variant = signature.get("variant")
        signature_value = signature.get("signature")
        timestamp = signature.get("timestamp")
        if not all(
            isinstance(item, str) and item
            for item in (variant, signature_value, timestamp)
        ):
            reasons.append("INVALID_LICK_SIGNATURE_ENVELOPE")
        else:
            unsigned_receipt = {
                key: value for key, value in receipt.items() if key != "signature"
            }
            try:
                verification = LICKEngine().validate(
                    unsigned_receipt,
                    signature=signature_value,
                    timestamp=timestamp,
                    variant=variant,
                )
                if not verification.valid:
                    reasons.append("LICK_SIGNATURE_INVALID")
            except ValueError:
                reasons.append("LICK_SIGNATURE_INVALID")

    if receipt_type == "RUNTIME_DIGEST":
        value = receipt.get("digestValue")
        if not _is_sha256(value):
            reasons.append("INVALID_RUNTIME_DIGEST")
        elif runtime_digest and value.lower() != runtime_digest.lower():
            reasons.append("RUNTIME_DIGEST_MISMATCH")
    if receipt_type == "CONFIG_DIGEST":
        value = receipt.get("digestValue")
        if not _is_sha256(value):
            reasons.append("INVALID_CONFIG_DIGEST")
        elif config_digest and value.lower() != config_digest.lower():
            reasons.append("CONFIG_DIGEST_MISMATCH")
    if receipt_type == "RUNTIME_HANDLER":
        if receipt.get("runtimeVerified") is not True:
            reasons.append("RUNTIME_HANDLER_NOT_VERIFIED")
        if runtime_digest and receipt.get("runtimeDigest") != runtime_digest:
            reasons.append("RUNTIME_HANDLER_DIGEST_MISMATCH")

    return reasons


def evaluate_receipt_dependencies(
    *,
    function_name: str,
    receipts: Mapping[str, Any] | Iterable[Any],
    runtime_digest: str | None = None,
    config_digest: str | None = None,
    correlation_id: str | None = None,
    matrix_path: Path = MATRIX_PATH,
    discovery_issues: Iterable[str] = (),
) -> Dict[str, Any]:
    matrix = load_matrix(matrix_path)
    functions = matrix["functions"]
    if function_name not in functions:
        return {
            "status": "HOLD",
            "decision": "HOLD",
            "matrixId": matrix["matrixId"],
            "function": function_name,
            "blockingReasons": ["UNKNOWN_FUNCTION"],
            "executionAuthorized": False,
            "activationPerformed": False,
        }

    normalized_correlation = correlation_id or str(uuid.uuid4())
    try:
        uuid.UUID(normalized_correlation)
    except ValueError:
        normalized_correlation = str(uuid.uuid4())

    grouped, normalization_issues = _receipt_mapping(receipts)
    valid_types = set(matrix["receiptTypes"])
    unexpected_types = sorted(set(grouped) - valid_types)
    global_issues = list(discovery_issues) + normalization_issues
    global_issues.extend(f"UNKNOWN_RECEIPT_TYPE:{item}" for item in unexpected_types)

    deduplicated: Dict[str, list[Dict[str, Any]]] = {}
    duplicate_conflicts: set[str] = set()
    for receipt_type, candidates in grouped.items():
        unique: Dict[str, Dict[str, Any]] = {}
        for receipt in candidates:
            try:
                fingerprint = _sha256_json(receipt)
            except (TypeError, ValueError):
                global_issues.append("MALFORMED_RECEIPT_ENTRY")
                continue
            unique.setdefault(fingerprint, receipt)
        deduplicated[receipt_type] = list(unique.values())
        if len(unique) > 1:
            duplicate_conflicts.add(receipt_type)

    now = datetime.now(timezone.utc)
    findings: Dict[str, Dict[str, Any]] = {}
    for receipt_type in functions[function_name].get("requires", []):
        candidates = deduplicated.get(receipt_type, [])
        if not candidates:
            findings[receipt_type] = {
                "status": "HOLD",
                "reasons": ["MISSING_RECEIPT"],
            }
            continue
        if receipt_type in duplicate_conflicts:
            findings[receipt_type] = {
                "status": "HOLD",
                "reasons": ["CONFLICTING_DUPLICATE_RECEIPT"],
            }
            continue
        reasons = _validate_receipt(
            receipt_type,
            candidates[0],
            matrix,
            expected_correlation_id=normalized_correlation,
            now=now,
            runtime_digest=runtime_digest,
            config_digest=config_digest,
        )
        findings[receipt_type] = {
            "status": "PASS" if not reasons else "HOLD",
            "reasons": reasons,
            "receiptId": candidates[0].get("receiptId"),
        }

    function_findings: Dict[str, Dict[str, Any]] = {}
    visited = {function_name}
    for dependency in functions[function_name].get("requiresFunctions", []):
        if dependency in visited:
            function_findings[dependency] = {
                "status": "HOLD",
                "blockingReasons": ["FUNCTION_DEPENDENCY_CYCLE"],
                "executionAuthorized": False,
                "activationPerformed": False,
            }
            continue
        visited.add(dependency)
        function_findings[dependency] = evaluate_receipt_dependencies(
            function_name=dependency,
            receipts=receipts,
            runtime_digest=runtime_digest,
            config_digest=config_digest,
            correlation_id=normalized_correlation,
            matrix_path=matrix_path,
            discovery_issues=discovery_issues,
        )
        visited.remove(dependency)

    blockers: list[str] = []
    blockers.extend(global_issues)
    blockers.extend(
        f"MISSING_RECEIPT:{name}"
        for name, result in findings.items()
        if "MISSING_RECEIPT" in result["reasons"]
    )
    blockers.extend(
        f"INVALID_RECEIPT:{name}"
        for name, result in findings.items()
        if result["status"] == "HOLD" and "MISSING_RECEIPT" not in result["reasons"]
    )
    blockers.extend(
        f"FUNCTION_HOLD:{name}"
        for name, result in function_findings.items()
        if result.get("status") != "PASS"
    )
    blockers = list(dict.fromkeys(blockers))
    status = "HOLD" if blockers else "PASS"
    evidence_fingerprints = sorted(
        receipt.get("evidenceDigest", "")
        for candidates in deduplicated.values()
        for receipt in candidates
    )
    return {
        "status": status,
        "decision": status,
        "matrixId": matrix["matrixId"],
        "matrixVersion": matrix.get("version"),
        "releaseClass": matrix["releaseClass"],
        "function": function_name,
        "correlationId": normalized_correlation,
        "evidenceDigest": _sha256_json(
            {
                "function": function_name,
                "receiptDigests": evidence_fingerprints,
                "correlationId": normalized_correlation,
            }
        ),
        "receiptFindings": findings,
        "functionFindings": function_findings,
        "blockingReasons": blockers,
        "onPass": list(functions[function_name].get("onPass") or []),
        "onFail": functions[function_name].get("onFail"),
        "eligibility": "READY_FOR_GOVERNED_HANDOFF" if status == "PASS" else "HOLD",
        "executionAuthorized": False,
        "activationPerformed": False,
        "synthetic": False,
        "runtimeMatch": status == "PASS",
        "conflictFree": status == "PASS",
    }


def evaluate_receipt_matrix(
    *,
    receipts: Mapping[str, Any] | Iterable[Any],
    correlation_id: str | None = None,
    matrix_path: Path = MATRIX_PATH,
    discovery_issues: Iterable[str] = (),
    runtime_digest: str | None = None,
    config_digest: str | None = None,
) -> Dict[str, Any]:
    matrix = load_matrix(matrix_path)
    results = {
        name: evaluate_receipt_dependencies(
            function_name=name,
            receipts=receipts,
            runtime_digest=runtime_digest,
            config_digest=config_digest,
            correlation_id=correlation_id,
            matrix_path=matrix_path,
            discovery_issues=discovery_issues,
        )
        for name in matrix["functions"]
    }
    return {
        "status": (
            "PASS"
            if results and all(item["status"] == "PASS" for item in results.values())
            else "HOLD"
        ),
        "matrixId": matrix["matrixId"],
        "matrixVersion": matrix.get("version"),
        "functions": results,
        "executionAuthorized": False,
        "activationPerformed": False,
    }
