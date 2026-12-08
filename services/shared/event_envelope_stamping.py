"""Shared audit-envelope stamping for Service Bus publish paths (PUB-05).

Mirrors the C# `Common.Fabric.Messaging.EventEnvelopeStamping` helper: every
event on the bus must carry correlationId, actorId, auditId and receiptId as
broker-visible application properties. Fields already present on the payload
are preserved (provenance belongs to the producer); absent fields are minted
so the audit chain is never broken.
"""

from __future__ import annotations

import os
import uuid
from typing import Any, Dict, Mapping, Optional

__all__ = ["extract_or_mint", "apply_to_message", "EnvelopeStamp"]


class EnvelopeStamp(Dict[str, str]):
    """Typed-as-dict stamp result: correlationId/actorId/auditId/receiptId (+causationId)."""


def _read(payload: Mapping[str, Any], *names: str) -> Optional[str]:
    for n in names:
        v = payload.get(n)
        if isinstance(v, str) and v.strip():
            return v
    return None


def extract_or_mint(payload: Optional[Mapping[str, Any]], default_actor_id: str) -> EnvelopeStamp:
    """Extract audit fields from a payload dict, minting any that are absent."""
    payload = payload if isinstance(payload, Mapping) else {}
    correlation_id = _read(payload, "correlationId", "correlation_id", "CorrelationId")
    causation_id = _read(payload, "causationId", "causation_id", "CausationId")
    actor_id = _read(payload, "actorId", "actor_id", "ActorId", "actor", "source", "Source")
    audit_id = _read(payload, "auditId", "audit_id", "AuditId")
    receipt_id = _read(payload, "receiptId", "receipt_id", "ReceiptId")

    stamp = EnvelopeStamp(
        correlationId=correlation_id or str(uuid.uuid4()),
        actorId=actor_id or os.environ.get("KORE_ACTOR_ID") or default_actor_id,
        auditId=audit_id or f"aud-{uuid.uuid4().hex}",
        receiptId=receipt_id or f"rcp-{uuid.uuid4().hex}",
    )
    if causation_id:
        stamp["causationId"] = causation_id
    return stamp


def apply_to_message(message: Any, payload: Optional[Mapping[str, Any]], default_actor_id: str) -> EnvelopeStamp:
    """Stamp an azure.servicebus.ServiceBusMessage with the audit envelope.

    Sets the broker correlation_id plus application properties
    correlationId/actorId/auditId/receiptId/schemaVersion (+causationId when present).
    `message` is typed as Any to avoid a hard import dependency at module load.
    """
    stamp = extract_or_mint(payload, default_actor_id)
    props: Dict[str, Any] = dict(getattr(message, "application_properties", None) or {})
    props.update(
        {
            "correlationId": stamp["correlationId"],
            "schemaVersion": "1.0",
            "actorId": stamp["actorId"],
            "auditId": stamp["auditId"],
            "receiptId": stamp["receiptId"],
        }
    )
    if "causationId" in stamp:
        props["causationId"] = stamp["causationId"]
    try:
        message.application_properties = props
    except Exception:
        pass
    try:
        if not getattr(message, "correlation_id", None):
            message.correlation_id = stamp["correlationId"]
    except Exception:
        pass
    return stamp
