"""Read-only verification of a supplied sovereign transaction evidence chain."""

from __future__ import annotations

import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from typing import Callable, Mapping, Sequence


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
                    if (
                        self.verify_signature(
                            canonical, receipt["signature"], tenant_id
                        )
                        is not True
                    ):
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
                }
            )
        if len(receipts) != len(STAGES):
            chain_valid = False
        report = {
            "eventType": "sovereign.transaction.blueprint.evaluated",
            "correlationId": correlation_id,
            "causationId": causation_id,
            "tenantId": tenant_id,
            "timestampUtc": now.isoformat(),
            "source": "sovereign-transaction-blueprint",
            "status": "PASS" if chain_valid else "FAIL",
            "evidenceCoverage": "COMPLETE" if chain_valid else "INCOMPLETE",
            "executionAuthorized": False,
            "findings": results,
            "unexpectedReceiptCount": max(0, len(receipts) - len(STAGES)),
        }
        try:
            self.emit_audit(report)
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
                self.publish_error("korenet-infrastructure-errors", failure)
            except Exception:
                delivery_errors.append("EVENTBUS_DELIVERY_FAILED")
            try:
                self.notify(failure)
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
