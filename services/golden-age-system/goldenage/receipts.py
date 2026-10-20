"""G.A.S. receipt ingest + chain evaluation pipeline.

EVENT → VALIDATE → AUTHORIZE → EVALUATE POLICY → EXECUTE → VERIFY → RECORD →
RECONCILE mapped onto evidence handling:

  ingest   — schema-shape check, hash binding recomputed, signature verified
             against the provisioned LICK key, persisted idempotently,
             outbox intent queued in the same operation.
  evaluate — the canonical blueprint verifier runs over the persisted chain;
             the report is persisted, audited, and fanned out. PASS never
             implies execution authorization.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from typing import Any, Mapping

from .blueprint import FIELDS, STAGES, TransactionBlueprintVerifier, canonical_receipt
from .lick import verify_receipt_signature

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class ReceiptRejected(ValueError):
    def __init__(self, reasons: list[str]):
        super().__init__(";".join(reasons))
        self.reasons = reasons


def validate_receipt_shape(receipt: Mapping) -> list[str]:
    """Static receipt validation before persistence."""
    reasons: list[str] = []
    if not isinstance(receipt, Mapping):
        return ["NOT_A_RECEIPT"]
    if receipt.get("stage") not in STAGES:
        reasons.append("UNKNOWN_STAGE")
    for name in FIELDS:
        if name == "predecessorReceiptId":
            value = receipt.get(name)
            if value is not None and not isinstance(value, str):
                reasons.append("INVALID_FIELD:predecessorReceiptId")
            continue
        value = receipt.get(name)
        if not isinstance(value, str) or not value.strip():
            reasons.append(f"INVALID_FIELD:{name}")
    for name in ("tenantId", "transactionId", "correlationId", "causationId", "receiptId"):
        value = receipt.get(name)
        if isinstance(value, str) and value.strip() and not _ID.match(value):
            reasons.append(f"UNSAFE_ID:{name}")
    digest = receipt.get("evidenceSha256")
    if not isinstance(digest, str) or not _HEX64.match(digest):
        reasons.append("INVALID_FIELD:evidenceSha256")
    signature = receipt.get("signature")
    if not isinstance(signature, str) or not signature.startswith("hmac-sha256:"):
        reasons.append("INVALID_FIELD:signature")
    observed = receipt.get("observedAtUtc")
    if isinstance(observed, str) and observed.strip():
        try:
            parsed = datetime.fromisoformat(observed.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                reasons.append("TIMEZONE_MISSING")
        except ValueError:
            reasons.append("MALFORMED_OBSERVED_AT")
    return reasons


class ReceiptPipeline:
    """Ingest + evaluate, bound to a store, an event queue, and a LICK key."""

    def __init__(self, store, config, outbox_enqueue, receipt_key: bytes | None):
        self._store = store
        self._config = config
        self._enqueue = outbox_enqueue
        self._key = receipt_key

    def ingest(self, receipt: Mapping) -> dict:
        reasons = validate_receipt_shape(receipt)
        canonical = None
        if not reasons:
            canonical = canonical_receipt(receipt)
            digest = hashlib.sha256(canonical).hexdigest()
            if digest != receipt["evidenceSha256"]:
                reasons.append("EVIDENCE_HASH_MISMATCH")
            if verify_receipt_signature(canonical, receipt["signature"], self._key) is not True:
                reasons.append("SIGNATURE_NOT_VERIFIED")
        if reasons:
            self._enqueue(
                self._config.errors_topic,
                "gas.receipt.rejected.v1",
                {
                    "reasons": reasons,
                    "correlationId": receipt.get("correlationId") if isinstance(receipt, Mapping) else None,
                },
                str(receipt.get("correlationId", "")) if isinstance(receipt, Mapping) else "",
            )
            raise ReceiptRejected(reasons)
        outcome = self._store.save_receipt(dict(receipt), hashlib.sha256(canonical).hexdigest())
        self._store.write_audit(
            "gas.receipt.ingested",
            receipt["correlationId"],
            {"receiptId": receipt["receiptId"], "stage": receipt["stage"], "outcome": outcome},
        )
        if outcome == "stored":
            self._enqueue(
                self._config.events_topic,
                "gas.receipt.stored.v1",
                {
                    "eventType": "gas.receipt.stored.v1",
                    "tenantId": receipt["tenantId"],
                    "transactionId": receipt["transactionId"],
                    "correlationId": receipt["correlationId"],
                    "causationId": receipt["causationId"],
                    "receiptId": receipt["receiptId"],
                    "stage": receipt["stage"],
                },
                receipt["correlationId"],
            )
        return {"outcome": outcome, "receiptId": receipt["receiptId"], "stage": receipt["stage"]}

    def evaluate(
        self,
        tenant_id: str,
        transaction_id: str,
        correlation_id: str,
        causation_id: str,
        receipt_key_verifier=None,
    ) -> dict:
        receipts = self._store.list_receipts(tenant_id, transaction_id)
        verify = receipt_key_verifier or (
            lambda canonical, signature, tenant: verify_receipt_signature(
                canonical, signature, self._key
            )
        )
        verifier = TransactionBlueprintVerifier(
            verify_signature=verify,
            emit_audit=lambda report: self._store.write_audit(
                "gas.evaluation", correlation_id, report
            ),
            publish_error=lambda topic, event: self._enqueue(
                topic, event.get("eventType", "gas.evaluation.failed.v1"), event,
                correlation_id,
            ),
            notify=lambda event: self._enqueue(
                self._config.events_topic,
                "gas.evaluation.notification.v1",
                event,
                correlation_id,
            ),
            max_age_seconds=self._config.max_receipt_age_seconds,
        )
        report = verifier.evaluate(
            receipts,
            tenant_id=tenant_id,
            transaction_id=transaction_id,
            correlation_id=correlation_id,
            causation_id=causation_id,
            now=datetime.now(timezone.utc),
        )
        report["transactionId"] = transaction_id
        report["evaluationId"] = self._store.save_evaluation(report)
        self._enqueue(
            self._config.events_topic,
            "gas.evaluation.completed.v1",
            {
                "eventType": "gas.evaluation.completed.v1",
                "evaluationId": report["evaluationId"],
                "tenantId": tenant_id,
                "transactionId": transaction_id,
                "correlationId": correlation_id,
                "causationId": causation_id,
                "status": report["status"],
                "evidenceCoverage": report["evidenceCoverage"],
                "executionAuthorized": False,
            },
            correlation_id,
        )
        return report
