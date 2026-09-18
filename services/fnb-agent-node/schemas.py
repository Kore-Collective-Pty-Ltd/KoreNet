"""Versioned canonical event schemas for the bank-rail Agent.Node fleet.

Every event carries the full envelope required by KoreNet doctrine —
eventId, eventType, schemaVersion, timestamp, producer, environment, bankId,
nodeId, correlationId, causationId, payload, payloadHash.

``payloadHash`` is computed over a canonical JSON serialisation (sorted keys,
no whitespace, UTF-8), so the same logical payload always hashes identically
regardless of dict ordering. That is what makes it usable for deduplication and
for proving on-bus content was not altered downstream.

SECRET SAFETY: ``build_event`` rejects any payload key whose name looks like
credential material. An event is broadcast to consumers, archived, and often
replayed — a secret that reaches the bus is a secret that has leaked.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Mapping, Optional

SCHEMA_VERSION = "1.0.0"

# Event types. Extending this tuple is the only way to introduce a new type —
# a free-string eventType is how unroutable events get onto a bus unnoticed.
AGENT_HEARTBEAT = "AgentHeartbeat"
AGENT_READINESS = "AgentReadiness"
LEDGER_TRANSACTION_OBSERVED = "LedgerTransactionObserved"
LEDGER_TRANSACTION_CANONICALIZED = "LedgerTransactionCanonicalized"
LEDGER_TRANSACTION_SYNCED = "LedgerTransactionSynced"
LEDGER_TRANSACTION_RECONCILED = "LedgerTransactionReconciled"
LEDGER_SYNC_FAILED = "LedgerSyncFailed"
LEDGER_RECONCILIATION_MISMATCH = "LedgerReconciliationMismatch"
VAULT_BINDING_CHANGED = "VaultBindingChanged"
CERTIFICATE_STATUS_CHANGED = "CertificateStatusChanged"

EVENT_TYPES = frozenset(
    {
        AGENT_HEARTBEAT,
        AGENT_READINESS,
        LEDGER_TRANSACTION_OBSERVED,
        LEDGER_TRANSACTION_CANONICALIZED,
        LEDGER_TRANSACTION_SYNCED,
        LEDGER_TRANSACTION_RECONCILED,
        LEDGER_SYNC_FAILED,
        LEDGER_RECONCILIATION_MISMATCH,
        VAULT_BINDING_CHANGED,
        CERTIFICATE_STATUS_CHANGED,
    }
)

# Existing korenet-servicebus topics. No per-bank topic sprawl: the estate has
# 167 bank profiles, and a seven-topic set per bank would be over a thousand
# entities to provision, secure and monitor. Routing is by eventType + bankId,
# which subscription filters already express.
TOPIC_FLEET = "korenet-fleet-events"
TOPIC_RAIL = "rail-events"
TOPIC_LEDGER = "ledger-events"
TOPIC_SETTLEMENT = "korenet-settlement-events"
TOPIC_AUDIT = "korenet-audit-events"
TOPIC_SENTINEL = "sentinel-events"
TOPIC_INFRA_ERRORS = "korenet-infrastructure-errors"
TOPIC_PAYMENT_ERRORS = "korenet-payment-errors"
TOPIC_SETTLEMENT_ERRORS = "korenet-settlement-errors"

TOPIC_FOR_EVENT: Mapping[str, str] = {
    AGENT_HEARTBEAT: TOPIC_SENTINEL,
    AGENT_READINESS: TOPIC_FLEET,
    LEDGER_TRANSACTION_OBSERVED: TOPIC_RAIL,
    LEDGER_TRANSACTION_CANONICALIZED: TOPIC_LEDGER,
    LEDGER_TRANSACTION_SYNCED: TOPIC_LEDGER,
    LEDGER_TRANSACTION_RECONCILED: TOPIC_SETTLEMENT,
    LEDGER_SYNC_FAILED: TOPIC_SETTLEMENT_ERRORS,
    LEDGER_RECONCILIATION_MISMATCH: TOPIC_SETTLEMENT_ERRORS,
    VAULT_BINDING_CHANGED: TOPIC_AUDIT,
    CERTIFICATE_STATUS_CHANGED: TOPIC_INFRA_ERRORS,
}

_SECRET_KEY_FRAGMENTS = (
    "secret",
    "password",
    "passwd",
    "pfx",
    "privatekey",
    "private_key",
    "clientsecret",
    "client_secret",
    "apikey",
    "api_key",
    "token",
    "bearer",
    "credential",
    "connectionstring",
    "connection_string",
    "pin",
    "cvv",
)


class SchemaViolation(ValueError):
    """The event does not satisfy the canonical envelope. Never published."""


def canonical_json(payload: Any) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)


def payload_hash(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def _assert_no_secrets(payload: Any, path: str = "payload") -> None:
    if isinstance(payload, Mapping):
        for key, value in payload.items():
            lowered = str(key).lower().replace("-", "").replace("_", "")
            for fragment in _SECRET_KEY_FRAGMENTS:
                if fragment.replace("_", "") in lowered:
                    raise SchemaViolation(
                        f"refusing to publish {path}.{key}: key name indicates credential material"
                    )
            _assert_no_secrets(value, f"{path}.{key}")
    elif isinstance(payload, (list, tuple)):
        for i, item in enumerate(payload):
            _assert_no_secrets(item, f"{path}[{i}]")


def _validate_sequence(
    stream_id: Optional[str], sequence_number: Optional[int]
) -> None:
    """A sequence without a stream cannot be ordered against anything."""
    if sequence_number is None:
        if stream_id:
            raise SchemaViolation("streamId supplied without a sequenceNumber")
        return
    if isinstance(sequence_number, bool) or not isinstance(sequence_number, int):
        raise SchemaViolation(
            f"sequenceNumber must be an integer, got {type(sequence_number).__name__}"
        )
    if sequence_number < 1:
        raise SchemaViolation(f"sequenceNumber must be positive, got {sequence_number}")
    if not stream_id:
        raise SchemaViolation("sequenceNumber supplied without a streamId")


def build_event(
    *,
    event_type: str,
    producer: str,
    environment: str,
    bank_id: str,
    node_id: str,
    correlation_id: str,
    payload: Dict[str, Any],
    causation_id: Optional[str] = None,
    event_id: Optional[str] = None,
    timestamp: Optional[datetime] = None,
    stream_id: Optional[str] = None,
    sequence_number: Optional[int] = None,
) -> Dict[str, Any]:
    """Build a canonical event. Raises rather than emitting a malformed envelope."""
    if event_type not in EVENT_TYPES:
        raise SchemaViolation(
            f"unknown eventType {event_type!r}; add it to EVENT_TYPES first"
        )
    if not correlation_id:
        raise SchemaViolation("correlationId is mandatory on every KoreNet event")
    if not isinstance(payload, dict):
        raise SchemaViolation("payload must be an object")
    _validate_sequence(stream_id, sequence_number)
    _assert_no_secrets(payload)

    return {
        "eventId": event_id or str(uuid.uuid4()),
        "eventType": event_type,
        "schemaVersion": SCHEMA_VERSION,
        "timestamp": (timestamp or datetime.now(timezone.utc)).isoformat(),
        "producer": producer,
        "environment": environment,
        "bankId": bank_id,
        "nodeId": node_id,
        "correlationId": correlation_id,
        "causationId": causation_id,
        "streamId": stream_id,
        "sequenceNumber": sequence_number,
        "payload": payload,
        "payloadHash": payload_hash(payload),
    }


def topic_for(event_type: str) -> str:
    try:
        return TOPIC_FOR_EVENT[event_type]
    except KeyError as exc:  # pragma: no cover - guarded by build_event
        raise SchemaViolation(f"no topic mapped for eventType {event_type!r}") from exc


def verify_event(event: Mapping[str, Any]) -> None:
    """Consumer-side validation. Used by contract tests and the sync worker."""
    required = (
        "eventId",
        "eventType",
        "schemaVersion",
        "timestamp",
        "producer",
        "environment",
        "bankId",
        "nodeId",
        "correlationId",
        "payload",
        "payloadHash",
    )
    missing = [f for f in required if f not in event]
    if missing:
        raise SchemaViolation(f"event missing required fields: {missing}")
    if event["eventType"] not in EVENT_TYPES:
        raise SchemaViolation(f"unknown eventType {event['eventType']!r}")
    expected = payload_hash(event["payload"])
    if event["payloadHash"] != expected:
        raise SchemaViolation(
            "payloadHash does not match payload — the event was altered in transit"
        )
    # Optional, so events predating stream sequencing stay valid; malformed is not.
    _validate_sequence(event.get("streamId"), event.get("sequenceNumber"))
