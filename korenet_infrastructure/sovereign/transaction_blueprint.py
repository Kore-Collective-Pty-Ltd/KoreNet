"""Read-only verification of a supplied sovereign transaction evidence chain."""

from __future__ import annotations

import hashlib
import hmac
from copy import deepcopy
import json
import logging
import re
from datetime import datetime, timezone
from typing import Callable, Mapping, Sequence
from pathlib import Path

from korenet_infrastructure.sovereign._evidence import (
    canonical_json,
    canonical_sha256,
    lick_sign,
    seal_phase,
)


STAGES = ("admit", "approve", "screen", "settle", "post", "visible", "attest")
FIELDS = (
    "stage",
    "tenantId",
    "transactionId",
    "correlationId",
    "causationId",
    "receiptId",
    "predecessorReceiptId",
    "observedAtUtc",
    "status",
)
logger = logging.getLogger(__name__)


def canonical_receipt(receipt: Mapping) -> bytes:
    """Bind scope, outcome, time and predecessor into the signed bytes."""
    return json.dumps(
        {name: receipt[name] for name in FIELDS},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    ).encode("utf-8")


class LickReceiptVerifier:
    """Verify the existing LICK envelope using a host-provided tenant key resolver."""

    def __init__(self, resolve_tenant_key: Callable[[str], bytes]):
        if not callable(resolve_tenant_key):
            raise ValueError("A trusted tenant key resolver is required")
        self.resolve_tenant_key = resolve_tenant_key

    def __call__(self, canonical: bytes, signature: str, tenant_id: str) -> bool:
        if not isinstance(signature, str) or not re.fullmatch(
            "[0-9a-f]{64}", signature
        ):
            return False
        payload = json.loads(canonical)
        if not isinstance(payload, dict) or set(payload) != set(FIELDS):
            return False
        if payload["tenantId"] != tenant_id:
            return False
        if canonical_json(payload).encode("utf-8") != canonical:
            return False
        key = self.resolve_tenant_key(tenant_id)
        if not isinstance(key, bytes) or len(key) < 32:
            raise ValueError(
                "A tenant-scoped LICK key of at least 32 bytes is required"
            )
        expected = lick_sign(key, canonical_sha256(payload), payload)
        return hmac.compare_digest(expected, signature)


class LickEvidenceAudit:
    """Seal verifier results into an explicitly configured evidence directory."""

    def __init__(self, resolve_tenant_key: Callable[[str], bytes], evidence_root: Path):
        if not callable(resolve_tenant_key):
            raise ValueError("A trusted tenant key resolver is required")
        if not isinstance(evidence_root, Path) or not evidence_root.is_absolute():
            raise ValueError("An explicit absolute evidence directory is required")
        self.resolve_tenant_key = resolve_tenant_key
        self.evidence_root = evidence_root

    def __call__(self, report: Mapping) -> dict:
        tenant_id = report["tenantId"]
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("A tenant-scoped audit report is required")
        key = self.resolve_tenant_key(tenant_id)
        if not isinstance(key, bytes) or len(key) < 32:
            raise ValueError(
                "A tenant-scoped LICK key of at least 32 bytes is required"
            )
        namespace = hashlib.sha256(tenant_id.encode("utf-8")).hexdigest()
        return seal_phase(
            key, self.evidence_root / namespace, "transaction-blueprint", dict(report)
        )


class TransactionBlueprintVerifier:
    """Verifies observations only; callbacks are trusted infrastructure adapters."""

    def __init__(
        self,
        *,
        verify_signature: Callable,
        emit_audit: Callable,
        publish_error: Callable,
        notify: Callable,
        max_age_seconds: int,
    ):
        callbacks = (verify_signature, emit_audit, publish_error, notify)
        if not all(callable(callback) for callback in callbacks):
            raise ValueError(
                "Signature, audit, error and notification adapters are required"
            )
        if type(max_age_seconds) is not int or max_age_seconds <= 0:
            raise ValueError("A positive evidence freshness threshold is required")
        self.verify_signature = verify_signature
        self.emit_audit = emit_audit
        self.publish_error = publish_error
        self.notify = notify
        self.max_age_seconds = max_age_seconds

    def evaluate(
        self,
        receipts: Sequence[Mapping],
        *,
        tenant_id: str,
        transaction_id: str,
        correlation_id: str,
        causation_id: str,
        now: datetime,
    ) -> dict:
        scope = (tenant_id, transaction_id, correlation_id, causation_id)
        if not all(isinstance(value, str) and value.strip() for value in scope):
            raise ValueError("Tenant, transaction and correlation lineage are required")
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("An explicit timezone is required for verification time")
        if not isinstance(receipts, Sequence) or isinstance(receipts, (str, bytes)):
            raise ValueError("A sequence of receipt records is required")
        receipts = tuple(
            dict(receipt) if isinstance(receipt, Mapping) else None
            for receipt in receipts
        )
        now = now.astimezone(timezone.utc)
        results = []
        predecessor = None
        previous_observed = None
        seen = set()
        chain_valid = True
        for index, stage in enumerate(STAGES):
            reasons = []
            observed = None
            receipt = receipts[index] if index < len(receipts) else None
            if not isinstance(receipt, Mapping):
                reasons.append("MISSING_RECEIPT")
            else:
                try:
                    if any(
                        not isinstance(receipt[name], str) or not receipt[name].strip()
                        for name in FIELDS
                        if name != "predecessorReceiptId"
                    ):
                        reasons.append("INVALID_RECEIPT_FIELDS")
                    if receipt["stage"] != stage:
                        reasons.append("STAGE_ORDER_MISMATCH")
                    if (
                        receipt["tenantId"],
                        receipt["transactionId"],
                        receipt["correlationId"],
                        receipt["causationId"],
                    ) != scope:
                        reasons.append("SCOPE_MISMATCH")
                    if receipt["status"] != "PASS":
                        reasons.append("STAGE_NOT_PASSED")
                    if receipt["receiptId"] in seen:
                        reasons.append("DUPLICATE_RECEIPT")
                    seen.add(receipt["receiptId"])
                    if receipt["predecessorReceiptId"] != predecessor:
                        reasons.append("RECEIPT_LINEAGE_MISMATCH")
                    observed = datetime.fromisoformat(
                        receipt["observedAtUtc"].replace("Z", "+00:00")
                    )
                    if observed.tzinfo is None or observed.utcoffset() is None:
                        reasons.append("TIMEZONE_MISSING")
                    else:
                        observed = observed.astimezone(timezone.utc)
                        age = (now - observed).total_seconds()
                        if age < 0 or age > self.max_age_seconds:
                            reasons.append("STALE_OR_FUTURE_EVIDENCE")
                        if (
                            previous_observed is not None
                            and observed < previous_observed
                        ):
                            reasons.append("STAGE_TIME_ORDER_MISMATCH")
                    canonical = canonical_receipt(receipt)
                    digest = receipt["evidenceSha256"]
                    if (
                        not isinstance(digest, str)
                        or not re.fullmatch("[0-9a-f]{64}", digest)
                        or hashlib.sha256(canonical).hexdigest() != digest
                    ):
                        reasons.append("EVIDENCE_HASH_MISMATCH")
                    signature = receipt["signature"]
                    try:
                        verified = self.verify_signature(
                            canonical, signature, tenant_id
                        )
                    except Exception:
                        reasons.append("VERIFICATION_ADAPTER_FAILED")
                    else:
                        if verified is not True:
                            reasons.append("SIGNATURE_NOT_VERIFIED")
                except (KeyError, TypeError, ValueError, OverflowError):
                    reasons.append("MALFORMED_RECEIPT")
                except Exception:
                    reasons.append("VERIFICATION_ADAPTER_FAILED")
            if not chain_valid:
                reasons.append("PREDECESSOR_NOT_VERIFIED")
            chain_valid = chain_valid and not reasons
            if isinstance(receipt, Mapping) and not reasons:
                predecessor = receipt["receiptId"]
                previous_observed = observed
            results.append(
                {
                    "stage": stage,
                    "status": "FAIL" if reasons else "PASS",
                    "reasons": reasons,
                    "verifiedEvidenceSha256": (
                        receipt["evidenceSha256"] if not reasons else None
                    ),
                }
            )
        if len(receipts) != len(STAGES):
            chain_valid = False
        report = {
            "eventType": "sovereign.transaction.blueprint.evaluated",
            "correlationId": correlation_id,
            "causationId": causation_id,
            "tenantId": tenant_id,
            "scopeSha256": canonical_sha256(
                {
                    "tenantId": tenant_id,
                    "transactionId": transaction_id,
                    "correlationId": correlation_id,
                    "causationId": causation_id,
                }
            ),
            "timestampUtc": now.isoformat(),
            "source": "sovereign-transaction-blueprint",
            "status": "PASS" if chain_valid else "FAIL",
            "evidenceCoverage": "COMPLETE" if chain_valid else "INCOMPLETE",
            "executionAuthorized": False,
            "findings": results,
            "unexpectedReceiptCount": max(0, len(receipts) - len(STAGES)),
        }
        try:
            self.emit_audit(deepcopy(report))
            report["auditStatus"] = "ADAPTER_COMPLETED"
        except Exception:
            report["status"] = "FAIL"
            report["evidenceCoverage"] = "INCOMPLETE"
            report["auditStatus"] = "FAILED"
        if report["status"] == "FAIL":
            failure = {
                **report,
                "eventType": "sovereign.transaction.blueprint.failed",
                "severity": "HIGH",
                "recommendedAction": "Review source receipts and verifier adapters; do not infer finality or execution authority",
            }
            logger.error(json.dumps(failure, sort_keys=True))
            delivery_errors = []
            try:
                self.publish_error("korenet-infrastructure-errors", deepcopy(failure))
            except Exception:
                delivery_errors.append("EVENTBUS_DELIVERY_FAILED")
            try:
                self.notify(deepcopy(failure))
            except Exception:
                delivery_errors.append("NOTIFICATION_DELIVERY_FAILED")
            if delivery_errors:
                logger.error(
                    json.dumps(
                        {**failure, "deliveryErrors": delivery_errors}, sort_keys=True
                    )
                )
                raise RuntimeError("; ".join(delivery_errors)) from None
        return report


def build_lick_blueprint_verifier(
    *,
    resolve_tenant_key: Callable[[str], bytes],
    evidence_root: Path,
    publish_error: Callable,
    notify: Callable,
    max_age_seconds: int,
) -> TransactionBlueprintVerifier:
    """Compose cryptographic adapters; production transports remain host-owned."""
    return TransactionBlueprintVerifier(
        verify_signature=LickReceiptVerifier(resolve_tenant_key),
        emit_audit=LickEvidenceAudit(resolve_tenant_key, evidence_root),
        publish_error=publish_error,
        notify=notify,
        max_age_seconds=max_age_seconds,
    )
