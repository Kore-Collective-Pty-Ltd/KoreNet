"""KoreID event store, CQRS projections & event publishing.

  * ``EventStore``  — append-only event log. In-memory by default (per AGENTS.md
    dev fallback); if ``KORENET_SQL_CONNECTION_STRING`` is set it persists to a
    SQL Server ``identity_events`` table (optimistic-concurrency on version).
  * ``IdentityRepository`` — loads/rehydrates the write-side aggregate and
    appends new events with the expected version.
  * ``IdentityProjection`` — CQRS read model rebuilt purely from the event stream
    (query side; never mutated directly).
  * ``EventPublisher`` — emits the canonical event envelope as a structured JSON
    log line (NO_EVENT_NO_ACTION, always-available durable record) and, when a
    Service Bus namespace + Workload Identity are present, also to a topic.

Error routing follows doctrine: any failure emits a structured error record to
the mapped ``korenet-*-errors`` topic mapping (never silently suppressed).
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
from datetime import datetime, timezone
from typing import Dict, List, Optional

from sql_event_store import SqlEventStore

from domain import DomainEvent, IdentityAggregate, IdentityError

_log = logging.getLogger("koreid-platform")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "koreid-platform"


class ConcurrencyError(IdentityError):
    """Raised when an append is attempted with a stale expected version."""


# --------------------------------------------------------------------------- event store

class EventStore(SqlEventStore):
    def __init__(self) -> None:
        super().__init__(SERVICE, DomainEvent, IdentityError, ConcurrencyError, _emit_error)

    def all_streams(self):
        return {identity: self.load(identity) for identity in self.all_ids()}


# --------------------------------------------------------------------------- repository

class IdentityRepository:
    def __init__(self, store: EventStore, publisher: "EventPublisher") -> None:
        self._store = store
        self._publisher = publisher

    def load(self, aggregate_id: str) -> Optional[IdentityAggregate]:
        events = self._store.load(aggregate_id)
        if not events:
            return None
        return IdentityAggregate.rehydrate(aggregate_id, events)

    def save_new(self, agg: IdentityAggregate, events: List[DomainEvent]) -> None:
        self._store.append(agg.aggregate_id, 0, events)
        for e in events:
            self._publisher.publish(e)

    def append(self, agg: IdentityAggregate, new_events: List[DomainEvent],
               expected_version: int) -> None:
        self._store.append(agg.aggregate_id, expected_version, new_events)
        for e in new_events:
            self._publisher.publish(e)


# --------------------------------------------------------------------------- projection (read model)

class IdentityProjection:
    """CQRS read model rebuilt from the event stream (query side)."""

    def __init__(self, store: EventStore) -> None:
        self._store = store

    def get(self, aggregate_id: str) -> Optional[Dict]:
        events = self._store.load(aggregate_id)
        if not events:
            return None
        return IdentityAggregate.rehydrate(aggregate_id, events).snapshot()

    def by_kore_id(self, kore_id: str) -> Optional[Dict]:
        for agg_id in self._store.all_streams():
            snap = self.get(agg_id)
            if snap and snap["koreId"] == kore_id:
                return snap
        return None

    def list_by_status(self, status: str) -> List[Dict]:
        out: List[Dict] = []
        for agg_id in self._store.all_streams():
            snap = self.get(agg_id)
            if snap and snap["status"] == status:
                out.append(snap)
        return out

    def audit_trail(self, aggregate_id: str) -> List[Dict]:
        return [e.envelope() for e in self._store.load(aggregate_id)]

    def credential_status(self, credential_id: str) -> Optional[Dict]:
        """Resolve a credential's revocation status across all identities.

        Rebuilt from the event stream (the credential -> revoked fold lives on
        the aggregate). Returns ``None`` when the credential id is unknown, so
        callers can treat unknown and revoked distinctly. The credential id is
        globally unique (issued as a UUID), so the first match is authoritative.
        """
        for agg_id in self._store.all_streams():
            agg = IdentityAggregate.rehydrate(agg_id, self._store.load(agg_id))
            cred = agg.credentials.get(credential_id)
            if cred is not None:
                return {
                    "credentialId": credential_id,
                    "aggregateId": agg_id,
                    "type": cred.get("type"),
                    "issuerDid": cred.get("issuerDid"),
                    "expiresAt": cred.get("expiresAt"),
                    "revoked": bool(cred.get("revoked")),
                    "status": "revoked" if cred.get("revoked") else "active",
                }
        return None


# --------------------------------------------------------------------------- event publisher

class EventPublisher:
    """Emits the canonical envelope to stdout and (optionally) Service Bus."""

    def __init__(self) -> None:
        self._sb_fqdn = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
        self._topic = os.getenv("KOREID_EVENT_TOPIC", "korenet-identity-events").strip()
        self._sender = None
        if self._sb_fqdn:
            self._init_bus()

    def _init_bus(self) -> None:
        try:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            client = ServiceBusClient(self._sb_fqdn, DefaultAzureCredential())
            self._sender = client.get_topic_sender(topic_name=self._topic)
        except Exception as exc:  # bus optional; stdout is the durable record
            _emit_error("infrastructure", "BUS_INIT_FAILED", str(exc),
                        correlation_id="startup")

    def publish(self, event: DomainEvent) -> None:
        env = event.envelope()
        _log.info(json.dumps({"korenet_event": env, "service": SERVICE}))
        if self._sender is not None:
            try:
                from azure.servicebus import ServiceBusMessage

                self._sender.send_messages(
                    ServiceBusMessage(json.dumps(env),
                                      content_type="application/json",
                                      correlation_id=event.correlation_id)
                )
            except Exception as exc:  # pragma: no cover - infra dependent
                _emit_error("infrastructure", "BUS_PUBLISH_FAILED", str(exc),
                            correlation_id=event.correlation_id)


# --------------------------------------------------------------------------- error routing

_ERROR_TOPICS = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "infrastructure": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
}


def _emit_error(category: str, code: str, message: str, *, correlation_id: str,
                severity: str = "HIGH") -> None:
    """Structured error record routed to the mapped topic (never suppressed)."""
    record = {
        "korenet_error": {
            "correlationId": correlation_id,
            "severity": severity,
            "topic": _ERROR_TOPICS.get(category, "korenet-infrastructure-errors"),
            "source": SERVICE,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "error": {"code": code, "message": message, "category": category},
        }
    }
    _log.error(json.dumps(record))


def emit_error(category: str, code: str, message: str, *, correlation_id: str,
               severity: str = "HIGH") -> None:
    _emit_error(category, code, message, correlation_id=correlation_id, severity=severity)
