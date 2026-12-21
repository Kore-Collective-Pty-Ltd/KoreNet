"""KoreTreasury event store, repository & event publishing (generic, reusable).

Same substrate as the other sovereign-stack verticals. In-memory by default;
SQL Server ``dbo.treasury_events`` when KORETREASURY_SQL_CONNECTION_STRING or
KORENET_SQL_CONNECTION_STRING is present. Apply the versioned schema first.
Optimistic concurrency on version; errors route to mapped korenet-*-errors
topics. Every event is published to Service Bus (best-effort) and always logged
as a canonical envelope on stdout (NO_EVENT_NO_ACTION).
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
import threading
from contextlib import closing
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Type, TypeVar

from domain import DomainEvent, TreasuryError

_log = logging.getLogger("koretreasury")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "koretreasury"
T = TypeVar("T")

_ODBC_DRIVER = "{ODBC Driver 18 for SQL Server}"


def odbc_dsn(dsn: str) -> str:
    """Adapt a SqlClient-style connection string for pyodbc / ODBC Driver 18.

    The shared cluster secret is written for .NET SqlClient: it has no ``Driver``
    and spells Entra modes with spaces (``Active Directory Service Principal``),
    both of which ODBC rejects. Other values are passed through unchanged.
    """
    aliases = {"user id": "UID", "username": "UID", "password": "PWD",
               "data source": "Server", "initial catalog": "Database"}
    parts = [p for p in (dsn or "").strip().split(";") if p.strip()]
    out: List[str] = []
    has_driver = False
    for part in parts:
        key, sep, value = part.partition("=")
        name = key.strip().lower()
        if sep and name in aliases:
            key = aliases[name]
        if name == "driver":
            has_driver = True
        elif name == "authentication" and sep:
            value = re.sub(r"\s+", "", value.strip())
        elif name in {"encrypt", "trustservercertificate"} and sep:
            value = {"true": "yes", "false": "no"}.get(value.strip().lower(), value.strip())
        out.append(f"{key.strip()}{sep}{value}" if sep else part)
    if not has_driver:
        out.insert(0, f"Driver={_ODBC_DRIVER}")
    return ";".join(out) + ";"


class ConcurrencyError(TreasuryError):
    """Raised when an append is attempted with a stale expected version."""


_EVENT_TYPES = {
    event_type.__name__: event_type for event_type in DomainEvent.__subclasses__()
}


def event_from_envelope(envelope: Dict[str, Any]) -> DomainEvent:
    """Decode a persisted canonical envelope into its concrete domain event."""
    event_type_name = (
        envelope.get("eventType", "")
        .removeprefix("korenet.treasury.")
        .removesuffix(".v1")
    )
    class_name = "".join(part.capitalize() for part in event_type_name.split("_"))
    event_type = _EVENT_TYPES.get(class_name)
    if event_type is None:
        raise TreasuryError(
            f"unsupported persisted event type: {envelope.get('eventType')}"
        )
    try:
        occurred_at = datetime.fromisoformat(envelope["occurredAt"])
        return event_type(
            aggregate_id=envelope["aggregateId"],
            correlation_id=envelope["correlationId"],
            event_id=envelope["eventId"],
            occurred_at=occurred_at,
            **envelope.get("payload", {}),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise TreasuryError("invalid persisted treasury event envelope") from exc


class EventStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._streams: Dict[str, List[DomainEvent]] = {}
        self._sql_dsn = (
            os.getenv("KORETREASURY_SQL_CONNECTION_STRING", "").strip()
            or os.getenv("KORENET_SQL_CONNECTION_STRING", "").strip()
            or None
        )
        self._sql_ready = False
        if self._sql_dsn:
            self._init_sql()

    def _connect_sql(self):
        import pyodbc

        return pyodbc.connect(odbc_dsn(self._sql_dsn), timeout=10, autocommit=False)

    def _init_sql(self) -> None:
        try:
            with closing(self._connect_sql()) as conn:
                conn.execute("""SELECT TOP (0) aggregate_id, version, event_id, event_type,
                    correlation_id, occurred_at, envelope FROM dbo.treasury_events""").fetchall()
            self._sql_ready = True
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error(
                "infrastructure", "SQL_INIT_FAILED", "SQL Server treasury schema is unavailable.", correlation_id="startup"
            )
            raise TreasuryError(
                "configured treasury persistence is unavailable"
            ) from exc

    def persistence_health(self, correlation_id: str) -> Dict[str, Any]:
        if not self._sql_dsn:
            return {"ready": True, "provider": "memory", "durability": "volatile"}
        try:
            with closing(self._connect_sql()) as conn:
                conn.execute("SELECT TOP (0) envelope FROM dbo.treasury_events").fetchall()
            return {"ready": True, "provider": "sqlserver", "durability": "persistent"}
        except Exception:
            emit_error("infrastructure", "SQL_READINESS_FAILED", "Treasury SQL readiness probe failed.", correlation_id=correlation_id)
            return {"ready": False, "provider": "sqlserver", "reason": "SQL persistence unavailable"}

    def append(
        self, aggregate_id: str, expected_version: int, events: List[DomainEvent]
    ) -> None:
        if not events:
            return
        if expected_version < 0 or any(event.aggregate_id != aggregate_id for event in events):
            raise TreasuryError("Invalid treasury stream identity or expected version")
        with self._lock:
            stream = self.load(aggregate_id)
            if len(stream) != expected_version:
                raise ConcurrencyError(
                    f"stale version for {aggregate_id}: expected {expected_version}, "
                    f"store has {len(stream)}"
                )
            if self._sql_ready:
                self._persist_sql(aggregate_id, expected_version, events)
            stream.extend(events)
            self._streams[aggregate_id] = stream

    def load(self, aggregate_id: str) -> List[DomainEvent]:
        with self._lock:
            if self._sql_ready:
                return self._load_sql(aggregate_id)
            return list(self._streams.get(aggregate_id, []))

    def all_ids(self) -> List[str]:
        with self._lock:
            if self._sql_ready:
                return self._all_ids_sql()
            return list(self._streams.keys())

    def _load_sql(self, aggregate_id: str) -> List[DomainEvent]:
        try:
            with closing(self._connect_sql()) as conn:
                rows = conn.execute(
                    """SELECT version, envelope FROM dbo.treasury_events
                       WHERE aggregate_id = ? ORDER BY version""",
                    (aggregate_id,),
                ).fetchall()
            events = []
            for version, envelope in rows:
                if version != len(events) + 1:
                    raise TreasuryError("Treasury event stream has a version gap")
                event = event_from_envelope(json.loads(envelope))
                if event.aggregate_id != aggregate_id:
                    raise TreasuryError("Treasury event envelope belongs to another stream")
                events.append(event)
            return events
        except TreasuryError:
            raise
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error(
                "infrastructure",
                "SQL_LOAD_FAILED",
                "SQL Server treasury replay failed.",
                correlation_id="treasury-read",
            )
            raise TreasuryError("failed to load treasury event stream") from exc

    def _all_ids_sql(self) -> List[str]:
        try:
            with closing(self._connect_sql()) as conn:
                rows = conn.execute(
                    "SELECT DISTINCT aggregate_id FROM dbo.treasury_events ORDER BY aggregate_id"
                ).fetchall()
            return [str(row[0]) for row in rows]
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error(
                "infrastructure",
                "SQL_LIST_FAILED",
                "SQL Server treasury stream listing failed.",
                correlation_id="treasury-read",
            )
            raise TreasuryError("failed to list treasury event streams") from exc

    def _persist_sql(
        self, aggregate_id: str, base_version: int, events: List[DomainEvent]
    ) -> None:
        try:
            with closing(self._connect_sql()) as conn:
                with conn:
                    conn.execute("SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;")
                    current = conn.execute("""SELECT COUNT(*), COALESCE(MAX(version), 0)
                        FROM dbo.treasury_events WITH (UPDLOCK, HOLDLOCK)
                        WHERE aggregate_id = ?""", (aggregate_id,)).fetchone()
                    if current[0] != base_version or current[1] != base_version:
                        raise ConcurrencyError("SQL Server treasury stream version changed")
                    for offset, evt in enumerate(events):
                        conn.execute(
                            """INSERT INTO dbo.treasury_events (aggregate_id, version, event_id,
                                   event_type, correlation_id, occurred_at, envelope)
                               VALUES (?,?,?,?,?,CAST(? AS datetimeoffset(7)),?)""",
                            (
                                aggregate_id,
                                base_version + offset + 1,
                                evt.event_id,
                                evt.event_type,
                                evt.correlation_id,
                                evt.occurred_at.isoformat(),
                                json.dumps(evt.envelope()),
                            ),
                        )
        except ConcurrencyError:
            emit_error("infrastructure", "SQL_CONCURRENCY_CONFLICT", "Treasury stream changed during append.", correlation_id=events[0].correlation_id)
            raise
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error(
                "infrastructure",
                "SQL_APPEND_FAILED",
                "SQL Server treasury append failed; no events published.",
                correlation_id=events[0].correlation_id,
            )
            raise TreasuryError("failed to persist treasury events") from exc


class Repository:
    def __init__(
        self,
        store: EventStore,
        publisher: "EventPublisher",
        rehydrate: Callable[[str, List[DomainEvent]], T],
        root_event_type: Type[DomainEvent],
    ) -> None:
        self._store = store
        self._publisher = publisher
        self._rehydrate = rehydrate
        self._root_event_type = root_event_type

    def load(self, aggregate_id: str) -> Optional[T]:
        events = self._store.load(aggregate_id)
        if not events:
            return None
        return self._rehydrate(aggregate_id, events)

    def list_all(self) -> List[T]:
        aggregates: List[T] = []
        for aggregate_id in self._store.all_ids():
            events = self._store.load(aggregate_id)
            if events and isinstance(events[0], self._root_event_type):
                aggregates.append(self._rehydrate(aggregate_id, events))
        return aggregates

    def save_new(self, aggregate_id: str, events: List[DomainEvent]) -> None:
        self._store.append(aggregate_id, 0, events)
        for e in events:
            self._publisher.publish(e)

    def append(
        self, aggregate_id: str, new_events: List[DomainEvent], expected_version: int
    ) -> None:
        self._store.append(aggregate_id, expected_version, new_events)
        for e in new_events:
            self._publisher.publish(e)

    def audit_trail(self, aggregate_id: str) -> List[Dict]:
        return [e.envelope() for e in self._store.load(aggregate_id)]


class EventPublisher:
    def __init__(self) -> None:
        self._sb_fqdn = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
        self._topic = os.getenv(
            "KORETREASURY_EVENT_TOPIC", "korenet-treasury-events"
        ).strip()
        self._sender = None
        if self._sb_fqdn:
            self._init_bus()

    def _init_bus(self) -> None:
        try:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            client = ServiceBusClient(self._sb_fqdn, DefaultAzureCredential())
            self._sender = client.get_topic_sender(topic_name=self._topic)
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error(
                "infrastructure", "BUS_INIT_FAILED", str(exc), correlation_id="startup"
            )

    def publish(self, event: DomainEvent) -> None:
        env = event.envelope()
        _log.info(json.dumps({"korenet_event": env, "service": SERVICE}))
        if self._sender is not None:
            try:
                from azure.servicebus import ServiceBusMessage

                self._sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(env),
                        content_type="application/json",
                        correlation_id=event.correlation_id,
                    )
                )
            except Exception as exc:  # pragma: no cover - infra dependent
                emit_error(
                    "infrastructure",
                    "BUS_PUBLISH_FAILED",
                    str(exc),
                    correlation_id=event.correlation_id,
                )


_ERROR_TOPICS = {
    "payment": "korenet-payment-errors",
    "settlement": "korenet-settlement-errors",
    "compliance": "korenet-compliance-errors",
    "infrastructure": "korenet-infrastructure-errors",
    "vault": "korenet-vault-errors",
}


def emit_error(
    category: str,
    code: str,
    message: str,
    *,
    correlation_id: str,
    severity: str = "HIGH",
) -> None:
    _log.error(
        json.dumps(
            {
                "korenet_error": {
                    "correlationId": correlation_id,
                    "severity": severity,
                    "topic": _ERROR_TOPICS.get(
                        category, "korenet-infrastructure-errors"
                    ),
                    "source": SERVICE,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "error": {"code": code, "message": message, "category": category},
                }
            }
        )
    )
