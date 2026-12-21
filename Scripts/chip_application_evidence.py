"""Independent chip projection receipt validation; no posting or bank inference."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone


class ApplicationEvidenceError(ValueError):
    pass


def _text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ApplicationEvidenceError(f"Missing evidence field: {field}")
    return value


def _timestamp(value: object, field: str) -> datetime:
    try:
        result = datetime.fromisoformat(_text(value, field))
    except ValueError as error:
        raise ApplicationEvidenceError(
            f"Invalid evidence timestamp: {field}"
        ) from error
    if result.utcoffset() is None:
        raise ApplicationEvidenceError(f"Timezone required: {field}")
    return result


def verify_application(
    chip_id: str,
    audit: dict,
    receipt: dict,
    target: str,
    consumer_id: str,
    *,
    now: datetime | None = None,
) -> dict:
    _text(chip_id, "chipId")
    _text(consumer_id, "consumerId")
    if target not in ("ledger", "mesh"):
        raise ApplicationEvidenceError("Unsupported application target")
    if consumer_id == "koreone-chip":
        raise ApplicationEvidenceError(
            "The producer cannot attest its own downstream application"
        )
    if not isinstance(audit, dict) or not isinstance(receipt, dict):
        raise ApplicationEvidenceError(
            "Source audit and independent receipt are required"
        )
    if audit.get("chipId") != chip_id or receipt.get("chipId") != chip_id:
        raise ApplicationEvidenceError(
            "Application evidence belongs to a different chip"
        )
    if receipt.get("target") != target or receipt.get("status") != "APPLIED":
        raise ApplicationEvidenceError(
            "Broker delivery or missing status is not committed application"
        )
    if receipt.get("consumerId") != consumer_id:
        raise ApplicationEvidenceError(
            "Receipt consumer differs from the approved consumer"
        )
    receipt_id = _text(receipt.get("receiptId"), "receiptId")
    source = audit.get("events")
    applied = receipt.get("events")
    if not isinstance(source, list) or not source or not isinstance(applied, list):
        raise ApplicationEvidenceError(
            "Nonempty source events and application receipt list required"
        )
    current = now or datetime.now(timezone.utc)
    if current.utcoffset() is None:
        raise ApplicationEvidenceError("Verification clock requires a timezone")
    by_id = {}
    for item in applied:
        if not isinstance(item, dict):
            raise ApplicationEvidenceError("Malformed receipt event")
        event_id = _text(item.get("eventId"), "receipt.eventId")
        if event_id in by_id:
            raise ApplicationEvidenceError("Duplicate downstream receipt event")
        by_id[event_id] = item
    ids = set()
    for event in source:
        if not isinstance(event, dict) or event.get("aggregateId") != chip_id:
            raise ApplicationEvidenceError("Malformed or unrelated source event")
        event_id = _text(event.get("eventId"), "source.eventId")
        correlation = _text(event.get("correlationId"), "source.correlationId")
        if event_id in ids:
            raise ApplicationEvidenceError("Duplicate source event")
        ids.add(event_id)
        item = by_id.get(event_id)
        if item is None:
            raise ApplicationEvidenceError("A source event has no application receipt")
        expected_hash = hashlib.sha256(
            json.dumps(
                event,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()
        if (
            item.get("eventSha256") != expected_hash
            or item.get("correlationId") != correlation
        ):
            raise ApplicationEvidenceError(
                "Application hash or correlation differs from source"
            )
        _text(item.get("projectionRef"), "projectionRef")
        applied_at = _timestamp(item.get("appliedAtUtc"), "appliedAtUtc")
        occurred_at = _timestamp(event.get("occurredAt"), "occurredAt")
        if not occurred_at <= applied_at <= current:
            raise ApplicationEvidenceError(
                "Application timestamp precedes its source or is in the future"
            )
    if set(by_id) != ids:
        raise ApplicationEvidenceError("Receipt includes unrelated events")
    return {
        "status": "PASS",
        "target": target,
        "consumerId": consumer_id,
        "receiptId": receipt_id,
        "verifiedEvents": len(ids),
        "chipId": chip_id,
        "verificationScope": "SOURCE_LINKED_APPLICATION_RECEIPTS",
        "bankAcknowledgementVerified": False,
    }


def verify_release_application(bundle: dict) -> dict:
    """Validate supplied independent records; this never creates consumer receipts."""
    if not isinstance(bundle, dict):
        raise ApplicationEvidenceError("Application evidence bundle must be an object")
    results = {}
    for target in ("ledger", "mesh"):
        try:
            record = bundle.get(target)
            if not isinstance(record, dict):
                raise ApplicationEvidenceError(
                    "Independent consumer evidence is missing"
                )
            results[target] = verify_application(
                bundle.get("chipId"),
                bundle.get("audit"),
                record.get("receipt"),
                target,
                record.get("consumerId"),
            )
        except (ApplicationEvidenceError, TypeError, ValueError) as error:
            results[target] = {"status": "FAIL", "reason": str(error)}
    return {
        "status": (
            "PASS"
            if all(item["status"] == "PASS" for item in results.values())
            else "FAIL"
        ),
        "eventType": "korenet.chip.application.verification",
        "correlationId": _text(bundle.get("correlationId"), "correlationId"),
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "targets": results,
        "receiptCreated": False,
        "financialExecution": False,
    }
