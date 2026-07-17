#!/usr/bin/env python3
"""
NCD issuance event publisher — Azure Service Bus fan-out for the Investec
EUR 100B NCD orchestrator (and any other NCD issuance record).

Contract
--------

The orchestrator calls ``publish_ncd_event(mode, record_id, correlation_id,
payload_summary, evidence_path, gate_reason, extras)`` at every lifecycle
transition. Each call fans the event out to three Service Bus topics so
that Teams, Sentinel, and any other Event-Hub-mirrored subscriber receive
it under the audience that owns the signal:

    gbcc-events          -> GBCC Ops Teams channel
    settlement-events    -> Treasury Ops Teams channel
    control-plane-events -> Ops Teams channel

Configuration
-------------

    AZURE_SERVICEBUS_CONNECTION_STRING / AZURE_SERVICE_BUS_CONNECTION_STRING /
    SERVICEBUS_CONNECTION_STRING / SERVICE_BUS_CONNECTION_STRING /
    KORENET_SERVICEBUS_CONNECTION_STRING
        Primary credential. If unset, the publisher logs a warning and
        no-ops cleanly (fail-soft; the orchestrator's primary artifact is
        still the local evidence pack).

    KORENET_EVENT_BUS_DISABLED=1
        Hard kill-switch for dry-runs where no bus contact is desired
        (e.g. air-gapped rehearsal).

    KORENET_NCD_EVENT_TOPICS
        Optional comma-separated override of the fan-out topic list.

Design notes
------------

The orchestrator is a short-lived CLI, so this publisher uses the
synchronous Service Bus SDK path (same pattern as
``korenet_infrastructure/services/error_event_bus.py``). A publish failure
NEVER raises out of ``publish_ncd_event``; it is logged and surfaced in
the evidence manifest under ``eventBus.deliveries``.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("investec-100b-eur-ncd.events")


DEFAULT_TOPICS: List[str] = [
    "gbcc-events",
    "settlement-events",
    "control-plane-events",
]

TRUTHY = {"1", "true", "TRUE", "True", "yes", "YES", "on", "ON"}


def _connection_string() -> Optional[str]:
    candidates = (
        "AZURE_SERVICEBUS_CONNECTION_STRING",
        "AZURE_SERVICE_BUS_CONNECTION_STRING",
        "SERVICEBUS_CONNECTION_STRING",
        "SERVICE_BUS_CONNECTION_STRING",
        "KORENET_SERVICEBUS_CONNECTION_STRING",
    )
    for key in candidates:
        value = os.environ.get(key)
        if value:
            return value
    return None


def _resolve_topics() -> List[str]:
    override = os.environ.get("KORENET_NCD_EVENT_TOPICS", "").strip()
    if not override:
        return list(DEFAULT_TOPICS)
    return [t.strip() for t in override.split(",") if t.strip()]


def _is_disabled() -> bool:
    return os.environ.get("KORENET_EVENT_BUS_DISABLED", "") in TRUTHY


@dataclass
class DeliveryResult:
    topic: str
    status: str  # "DELIVERED" | "SKIPPED" | "FAILED"
    detail: str = ""
    message_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic": self.topic,
            "status": self.status,
            "detail": self.detail,
            "messageId": self.message_id,
        }


@dataclass
class PublishOutcome:
    enabled: bool
    reason: str
    deliveries: List[DeliveryResult] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "enabled": self.enabled,
            "reason": self.reason,
            "deliveries": [d.to_dict() for d in self.deliveries],
        }


def build_event(
    *,
    mode: str,
    record_id: str,
    correlation_id: str,
    payload_summary: Dict[str, Any],
    evidence_path: str,
    gate_reason: str,
    extras: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Produce the canonical NCD issuance event envelope.

    Schema is stable across modes so downstream adaptive-card renderers
    and ticket-raisers can treat it uniformly.
    """
    event: Dict[str, Any] = {
        "schemaVersion": "1.0",
        "eventType": f"ncd.issuance.{mode.lower()}",
        "mode": mode,
        "recordId": record_id,
        "correlationId": correlation_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "summary": payload_summary,
        "evidencePath": evidence_path,
        "gate": {"reason": gate_reason},
        "audiences": ["gbcc", "treasury-ops", "ops"],
        "actions": [
            {"kind": "logCall", "team": "gbcc", "label": "Log call with GBCC"},
            {"kind": "logCall", "team": "ops", "label": "Log call with Ops"},
            {
                "kind": "logCall",
                "team": "treasury-ops",
                "label": "Log call with Treasury Ops",
            },
        ],
    }
    if extras:
        event["extras"] = extras
    return event


def publish_ncd_event(
    *,
    mode: str,
    record_id: str,
    correlation_id: str,
    payload_summary: Dict[str, Any],
    evidence_path: str,
    gate_reason: str,
    extras: Optional[Dict[str, Any]] = None,
    topics: Optional[List[str]] = None,
) -> PublishOutcome:
    """Fan an NCD event out to each configured topic. Fail-soft.

    Returns a :class:`PublishOutcome` describing per-topic results so the
    orchestrator can persist them into the evidence manifest for audit.
    """
    if _is_disabled():
        return PublishOutcome(
            enabled=False,
            reason="KORENET_EVENT_BUS_DISABLED set — publish skipped",
        )

    conn = _connection_string()
    if not conn:
        return PublishOutcome(
            enabled=False,
            reason=(
                "No Service Bus connection string "
                "(AZURE_SERVICEBUS_CONNECTION_STRING / "
                "AZURE_SERVICE_BUS_CONNECTION_STRING / "
                "SERVICEBUS_CONNECTION_STRING / "
                "SERVICE_BUS_CONNECTION_STRING / "
                "KORENET_SERVICEBUS_CONNECTION_STRING) in env — publish skipped"
            ),
        )

    envelope = build_event(
        mode=mode,
        record_id=record_id,
        correlation_id=correlation_id,
        payload_summary=payload_summary,
        evidence_path=evidence_path,
        gate_reason=gate_reason,
        extras=extras,
    )
    body = json.dumps(envelope, separators=(",", ":"))
    resolved_topics = topics or _resolve_topics()

    try:
        from azure.servicebus import ServiceBusClient, ServiceBusMessage
    except ImportError as exc:
        logger.warning(
            "azure-servicebus SDK not installed (%s) — NCD events not published", exc
        )
        return PublishOutcome(
            enabled=False,
            reason=f"azure-servicebus SDK not installed: {exc}",
            deliveries=[
                DeliveryResult(topic=t, status="SKIPPED", detail="sdk-missing")
                for t in resolved_topics
            ],
        )

    outcome = PublishOutcome(enabled=True, reason="Service Bus configured")
    try:
        with ServiceBusClient.from_connection_string(conn) as client:
            for topic in resolved_topics:
                message_id = uuid.uuid4().hex
                try:
                    sender = client.get_topic_sender(topic_name=topic)
                    with sender:
                        msg = ServiceBusMessage(
                            body=body,
                            content_type="application/json",
                            subject=envelope["eventType"],
                            message_id=message_id,
                            application_properties={
                                "recordId": record_id,
                                "correlationId": correlation_id,
                                "mode": mode,
                                "audience": topic,
                            },
                        )
                        sender.send_messages(msg)
                    logger.info(
                        "Published NCD event %s to topic %s (message_id=%s)",
                        envelope["eventType"],
                        topic,
                        message_id,
                    )
                    outcome.deliveries.append(
                        DeliveryResult(
                            topic=topic,
                            status="DELIVERED",
                            message_id=message_id,
                        )
                    )
                except Exception as topic_exc:  # noqa: BLE001 — fail-soft per topic
                    logger.error(
                        "Failed to publish NCD event to topic %s: %s",
                        topic,
                        topic_exc,
                    )
                    outcome.deliveries.append(
                        DeliveryResult(
                            topic=topic,
                            status="FAILED",
                            detail=str(topic_exc),
                            message_id=message_id,
                        )
                    )
    except Exception as client_exc:  # noqa: BLE001 — fail-soft on client init too
        logger.error("Service Bus client error during NCD publish: %s", client_exc)
        outcome.enabled = False
        outcome.reason = f"Service Bus client error: {client_exc}"
        outcome.deliveries = [
            DeliveryResult(topic=t, status="FAILED", detail=str(client_exc))
            for t in resolved_topics
        ]

    return outcome
