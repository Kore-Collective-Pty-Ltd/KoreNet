"""KoreOne chip event store, repository & event publishing.

Same substrate as korecard-issuing and the other sovereign-stack verticals:
in-memory by default; SQL Server ``dbo.chip_events`` when KORENET_SQL_CONNECTION_STRING
is present. Optimistic concurrency on version. Every event is published to Service
Bus (retryable fan-out, with durable delivery receipts when SQL is configured)
and always logged as a canonical envelope on stdout
(NO_EVENT_NO_ACTION). Errors route to the mapped ``korenet-*-errors`` topics.
"""

from __future__ import annotations

import json
import logging
import os
import re
import struct
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, TypeVar

import chip_domain
from chip_domain import ChipError, DomainEvent

_log = logging.getLogger("koreone-chip")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "koreone-chip"
T = TypeVar("T")

_SQL_SCOPE = "https://database.windows.net/.default"
_SQL_ACCESS_TOKEN_ATTR = 1256  # SQL_COPT_SS_ACCESS_TOKEN
_OPTION = re.compile(r"\s*([^;=]+?)\s*=\s*(\{(?:[^}]|}})*\}|[^;{}]*)(?:;|$)")
_TOKEN_LOCK = threading.Lock()
_TOKEN_CACHE: Dict[str, tuple] = {}


def _parse_options(value: str) -> Dict[str, str]:
    aliases = {
        "data source": "server",
        "initial catalog": "database",
        "user id": "uid",
        "username": "uid",
        "password": "pwd",
    }
    options: Dict[str, str] = {}
    position = 0
    while position < len(value):
        match = _OPTION.match(value, position)
        if match is None:
            raise ValueError("Malformed SQL Server connection string")
        key = aliases.get(match[1].lower(), match[1].lower())
        if key in options or key in {"host", "port", "dbname", "sslmode", "ssl mode"}:
            raise ValueError("Duplicate or PostgreSQL connection option")
        options[key] = match[2].strip()
        position = match.end()
    return options


def _unbrace(value: Optional[str]) -> Optional[str]:
    if value and value.startswith("{") and value.endswith("}"):
        return value[1:-1].replace("}}", "}")
    return value


def _entra_token_attrs(
    client_id: Optional[str], client_secret: Optional[str]
) -> Dict[int, bytes]:
    """Fetch the SQL access token with azure-identity, cached until 5 minutes before expiry.

    The driver's own ActiveDirectory* login modes intermittently hang until the
    login timeout (HYT00) against KoreNetProd, so the token is acquired here and
    passed via SQL_COPT_SS_ACCESS_TOKEN instead.
    """
    cache_key = client_id or "workload-identity"
    with _TOKEN_LOCK:
        cached = _TOKEN_CACHE.get(cache_key)
        if cached is None or time.time() > cached[1] - 300:
            if client_id and client_secret:
                from azure.identity import ClientSecretCredential

                tenant_id = os.getenv("AZURE_TENANT_ID", "").strip()
                if not tenant_id:
                    raise ChipError(
                        "AZURE_TENANT_ID is required for service-principal SQL login"
                    )
                credential = ClientSecretCredential(tenant_id, client_id, client_secret)
            else:
                from azure.identity import DefaultAzureCredential

                credential = DefaultAzureCredential(
                    exclude_interactive_browser_credential=True
                )
            access = credential.get_token(_SQL_SCOPE)
            cached = (access.token, access.expires_on)
            _TOKEN_CACHE[cache_key] = cached
    encoded = cached[0].encode("utf-16-le")
    return {
        _SQL_ACCESS_TOKEN_ATTR: struct.pack(f"<I{len(encoded)}s", len(encoded), encoded)
    }


def connect_args(dsn: str) -> tuple:
    """Return (dsn, pyodbc kwargs); Entra logins use an access token, never the driver's AD modes."""
    options = _parse_options(dsn)
    auth = options.pop("authentication", "").strip("{}").lower()
    azure_host = "database.windows.net" in options.get("server", "").lower()
    kwargs: Dict[str, object] = {"autocommit": False, "timeout": 15}
    if auth.startswith("activedirectory") or (
        not auth and azure_host and "pwd" not in options
    ):
        uid = _unbrace(options.pop("uid", None))
        pwd = _unbrace(options.pop("pwd", None))
        kwargs["attrs_before"] = _entra_token_attrs(uid, pwd)
    elif auth:
        options["authentication"] = auth
    return ";".join(f"{key}={option}" for key, option in options.items()) + ";", kwargs


def _sql_error_detail(exc: Exception) -> str:
    state = (
        exc.args[0]
        if exc.args and isinstance(exc.args[0], str) and len(exc.args[0]) == 5
        else None
    )
    return f"{type(exc).__name__}:{state}" if state else type(exc).__name__


def normalize_dsn(dsn: str) -> str:
    """Accept only SQL Server ODBC configuration, preserving braced values."""
    value = (dsn or "").strip()
    if not value or value.lower().startswith(("postgres://", "postgresql://")):
        raise ValueError("A SQL Server ODBC connection string is required")
    options = _parse_options(value)
    for key, allowed, default in (
        (
            "driver",
            {"odbc driver 18 for sql server"},
            "{ODBC Driver 18 for SQL Server}",
        ),
        ("encrypt", {"yes", "true", "mandatory", "strict"}, "yes"),
        ("trustservercertificate", {"no", "false"}, "no"),
    ):
        option = options.get(key, default)
        if option.strip("{}").lower() not in allowed:
            raise ValueError("Unsafe SQL Server connection option")
        options[key] = {"true": "yes", "false": "no"}.get(
            option.strip("{}").lower(), option
        )
    if "authentication" in options:
        # .NET SqlClient spells Entra modes with spaces ("Active Directory
        # Service Principal"); ODBC Driver 18 only accepts the unspaced form.
        options["authentication"] = re.sub(
            r"\s+", "", options["authentication"].strip("{}")
        )
    if not options.get("server") or not options.get("database"):
        raise ValueError("Explicit SQL Server and database are required")
    return ";".join(f"{key}={option}" for key, option in options.items()) + ";"


class ConcurrencyError(ChipError):
    """Raised when an append is attempted with a stale expected version."""


class EventStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._streams: Dict[str, List[DomainEvent]] = {}
        self._deliveries: set[tuple[str, str]] = set()
        raw = (
            os.getenv("KORENET_SQL_CONNECTION_STRING")
            or os.getenv("SQL_CONNECTION_STRING")
            or ""
        ).strip()
        if not raw and os.getenv("KORENET_PG_CONNECTION_STRING", "").strip():
            emit_error(
                "infrastructure",
                "LEGACY_PG_REQUIRES_PORT",
                "Legacy PostgreSQL chip persistence must be migrated and an SQL Server target configured",
                correlation_id="startup",
            )
            raise ChipError(
                "PostgreSQL chip persistence requires an explicit SQL Server port"
            )
        try:
            self._sql_dsn = normalize_dsn(raw) if raw else None
        except ValueError as exc:
            emit_error(
                "infrastructure",
                "SQL_CONFIG_INVALID",
                "SQL Server configuration rejected",
                correlation_id="startup",
            )
            raise ChipError("Invalid SQL Server chip configuration") from exc
        if self._sql_dsn:
            with self._connection("startup") as conn:
                cur = conn.cursor()
                try:
                    cur.execute(
                        """SELECT TOP (0) e.aggregate_id, e.version, e.event_id, e.envelope
                                   FROM dbo.chip_events e
                                   LEFT JOIN dbo.chip_event_deliveries d ON d.event_id = e.event_id"""
                    )
                finally:
                    cur.close()

    @contextmanager
    def _connection(self, correlation_id: str):
        conn = None
        try:
            import pyodbc

            dsn, kwargs = connect_args(self._sql_dsn)
            conn = pyodbc.connect(dsn, **kwargs)
            conn.timeout = 15
            yield conn
        except ConcurrencyError:
            raise
        except Exception as exc:
            emit_error(
                "infrastructure",
                "SQL_STORE_FAILED",
                _sql_error_detail(exc),
                correlation_id=correlation_id,
            )
            raise ChipError("SQL Server chip store unavailable") from exc
        finally:
            if conn is not None:
                try:
                    conn.rollback()
                finally:
                    conn.close()

    def append(
        self, aggregate_id: str, expected_version: int, events: List[DomainEvent]
    ) -> None:
        if not events:
            return
        if any(event.aggregate_id != aggregate_id for event in events):
            raise ChipError("Event aggregate identity mismatch")
        with self._lock:
            if self._sql_dsn:
                self._persist_sql(aggregate_id, expected_version, events)
                return
            stream = self._streams.setdefault(aggregate_id, [])
            if len(stream) != expected_version:
                raise ConcurrencyError(
                    f"stale version for {aggregate_id}: expected {expected_version}, "
                    f"store has {len(stream)}"
                )
            stream.extend(events)

    def load(self, aggregate_id: str) -> List[DomainEvent]:
        with self._lock:
            if self._sql_dsn:
                with self._connection("chip-load") as conn:
                    cur = conn.cursor()
                    try:
                        cur.execute(
                            "SELECT version, envelope FROM dbo.chip_events WHERE aggregate_id = ? ORDER BY version",
                            (aggregate_id,),
                        )
                        rows = cur.fetchall()
                        events = []
                        for version, envelope in rows:
                            if version != len(events) + 1:
                                raise ChipError("Chip event version gap")
                            event = _decode_event(envelope)
                            if event.aggregate_id != aggregate_id:
                                raise ChipError("Stored chip identity mismatch")
                            events.append(event)
                        return events
                    finally:
                        cur.close()
            return list(self._streams.get(aggregate_id, []))

    def all_ids(self) -> List[str]:
        with self._lock:
            if self._sql_dsn:
                with self._connection("chip-list") as conn:
                    cur = conn.cursor()
                    try:
                        cur.execute(
                            "SELECT DISTINCT aggregate_id FROM dbo.chip_events ORDER BY aggregate_id"
                        )
                        return [row[0] for row in cur.fetchall()]
                    finally:
                        cur.close()
            return list(self._streams.keys())

    def _persist_sql(
        self, aggregate_id: str, base_version: int, events: List[DomainEvent]
    ) -> None:
        with self._connection(events[0].correlation_id) as conn:
            cur = conn.cursor()
            try:
                cur.execute(
                    "SELECT COALESCE(MAX(version), 0) FROM dbo.chip_events WITH (UPDLOCK, HOLDLOCK) WHERE aggregate_id = ?",
                    (aggregate_id,),
                )
                if cur.fetchone()[0] != base_version:
                    raise ConcurrencyError("Stale chip stream version")
                for i, evt in enumerate(events):
                    cur.execute(
                        """INSERT INTO dbo.chip_events (aggregate_id, version, event_id,
                               event_type, correlation_id, occurred_at, envelope)
                           VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (
                            aggregate_id,
                            base_version + i + 1,
                            evt.event_id,
                            evt.event_type,
                            evt.correlation_id,
                            evt.occurred_at.isoformat(),
                            json.dumps(evt.envelope()),
                        ),
                    )
                conn.commit()
            finally:
                cur.close()

    def pending(
        self, topic: str, aggregate_id: Optional[str] = None, limit: int = 100
    ) -> List[DomainEvent]:
        with self._lock:
            if self._sql_dsn:
                with self._connection("chip-sync") as conn:
                    cur = conn.cursor()
                    try:
                        cur.execute(
                            """SELECT TOP (?) e.envelope FROM dbo.chip_events e
                               LEFT JOIN dbo.chip_event_deliveries d
                                 ON d.event_id = e.event_id AND d.topic = ?
                               WHERE d.event_id IS NULL AND (? IS NULL OR e.aggregate_id = ?)
                               ORDER BY e.aggregate_id, e.version""",
                            (limit, topic, aggregate_id, aggregate_id),
                        )
                        return [_decode_event(row[0]) for row in cur.fetchall()]
                    finally:
                        cur.close()
            return [
                event
                for key, stream in sorted(self._streams.items())
                if aggregate_id is None or key == aggregate_id
                for event in stream
                if (event.event_id, topic) not in self._deliveries
            ][:limit]

    def delivered(self, event: DomainEvent, topic: str) -> None:
        with self._lock:
            if self._sql_dsn:
                with self._connection(event.correlation_id) as conn:
                    cur = conn.cursor()
                    try:
                        cur.execute(
                            """INSERT INTO dbo.chip_event_deliveries (event_id, topic, published_at)
                               SELECT ?, ?, ?
                               WHERE NOT EXISTS (
                                 SELECT 1 FROM dbo.chip_event_deliveries WITH (UPDLOCK, HOLDLOCK)
                                 WHERE event_id = ? AND topic = ?)""",
                            (
                                event.event_id,
                                topic,
                                datetime.now(timezone.utc).isoformat(),
                                event.event_id,
                                topic,
                            ),
                        )
                        conn.commit()
                    finally:
                        cur.close()
            else:
                self._deliveries.add((event.event_id, topic))

    def delivery_status(self, aggregate_id: str, topics: List[str]) -> Dict:
        events = self.load(aggregate_id)
        return {
            topic: {
                "total": len(events),
                "pending": len(self.pending(topic, aggregate_id, len(events) or 1)),
            }
            for topic in topics
        }


def _decode_event(raw: str) -> DomainEvent:
    envelope = json.loads(raw)
    for name in chip_domain.__all__:
        event_class = getattr(chip_domain, name)
        if isinstance(event_class, type) and issubclass(event_class, DomainEvent):
            if event_class("", "").event_type == envelope["eventType"]:
                return event_class(
                    aggregate_id=envelope["aggregateId"],
                    correlation_id=envelope["correlationId"],
                    event_id=envelope["eventId"],
                    occurred_at=datetime.fromisoformat(envelope["occurredAt"]),
                    **envelope["payload"],
                )
    raise ChipError("Unknown stored chip event type")


class Repository:
    def __init__(
        self,
        store: EventStore,
        publisher: "EventPublisher",
        rehydrate: Callable[[str, List[DomainEvent]], T],
    ) -> None:
        self._store = store
        self._publisher = publisher
        self._rehydrate = rehydrate
        self._delivery_lock = threading.RLock()

    def load(self, aggregate_id: str) -> Optional[T]:
        events = self._store.load(aggregate_id)
        if not events:
            return None
        return self._rehydrate(aggregate_id, events)

    def exists(self, aggregate_id: str) -> bool:
        return bool(self._store.load(aggregate_id))

    def all_ids(self) -> List[str]:
        return self._store.all_ids()

    def save_new(self, aggregate_id: str, events: List[DomainEvent]) -> None:
        self._store.append(aggregate_id, 0, events)
        self.flush(aggregate_id)

    def append(
        self, aggregate_id: str, new_events: List[DomainEvent], expected_version: int
    ) -> None:
        self._store.append(aggregate_id, expected_version, new_events)
        self.flush(aggregate_id)

    def flush(self, aggregate_id: Optional[str] = None) -> None:
        with self._delivery_lock:
            for topic in self._publisher.topics:
                for event in self._store.pending(topic, aggregate_id):
                    if not self._publisher.publish(event, topic):
                        break
                    self._store.delivered(event, topic)

    def sync_status(self, aggregate_id: str) -> Dict:
        topics = self._store.delivery_status(aggregate_id, self._publisher.topics)
        return {
            "transport": (
                "SERVICE_BUS" if self._publisher.configured else "UNCONFIGURED"
            ),
            "persistence": "SQL_SERVER" if self._store._sql_dsn else "VOLATILE_MEMORY",
            "deliveryState": (
                "BROKER_ACCEPTED"
                if self._publisher.configured
                and all(row["pending"] == 0 for row in topics.values())
                else "PENDING"
            ),
            "consumerApplicationState": "UNKNOWN",
            "topics": topics,
        }

    def audit_trail(self, aggregate_id: str) -> List[Dict]:
        return [e.envelope() for e in self._store.load(aggregate_id)]


class EventPublisher:
    def __init__(self) -> None:
        self._sb_fqdn = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
        self._topic = os.getenv("KORECHIP_EVENT_TOPIC", "korenet-card-events").strip()
        self.topics = list(
            dict.fromkeys(
                [
                    self._topic,
                    os.getenv("KORECHIP_LEDGER_TOPIC", "ledger-events").strip(),
                    os.getenv("KORECHIP_MESH_TOPIC", "agent-sync").strip(),
                ]
            )
        )
        if any(not topic for topic in self.topics):
            emit_error(
                "infrastructure",
                "SYNC_CONFIG_INVALID",
                "Chip delivery topics must not be empty",
                correlation_id="startup",
            )
            raise ChipError("Chip delivery topics must not be empty")
        self._senders = {}
        self._client = None

    @property
    def configured(self) -> bool:
        return bool(self._sb_fqdn)

    def _init_bus(self) -> bool:
        try:
            from azure.identity import DefaultAzureCredential
            from azure.servicebus import ServiceBusClient

            self._client = ServiceBusClient(self._sb_fqdn, DefaultAzureCredential())
            self._senders = {
                topic: self._client.get_topic_sender(topic_name=topic)
                for topic in self.topics
            }
        except Exception as exc:  # pragma: no cover - infra dependent
            emit_error(
                "infrastructure",
                "BUS_INIT_FAILED",
                type(exc).__name__,
                correlation_id="startup",
            )
            return False
        return True

    def publish(self, event: DomainEvent, topic: Optional[str] = None) -> bool:
        topic = topic or self._topic
        env = event.envelope()
        env["causationId"] = event.event_id
        env["timestampUtc"] = event.occurred_at.isoformat()
        _log.info(json.dumps({"korenet_event": env, "service": SERVICE}))
        if not self.configured:
            return False
        if not self._senders and not self._init_bus():
            return False
        sender = self._senders[topic]
        if sender is not None:
            try:
                from azure.servicebus import ServiceBusMessage

                sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(env),
                        content_type="application/json",
                        message_id=event.event_id,
                        subject=event.event_type,
                        correlation_id=event.correlation_id,
                    )
                )
                return True
            except Exception as exc:  # pragma: no cover - infra dependent
                emit_error(
                    "infrastructure",
                    "BUS_PUBLISH_FAILED",
                    type(exc).__name__,
                    correlation_id=event.correlation_id,
                )
        return False

    def close(self) -> None:
        if self._client is not None:
            self._client.close()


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
    envelope = {
        "correlationId": correlation_id,
        "severity": severity,
        "topic": _ERROR_TOPICS.get(category, "korenet-infrastructure-errors"),
        "source": SERVICE,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "causationId": correlation_id,
        "eventType": "korenet.chip.error.v1",
        "error": {"code": code, "message": message, "category": category},
    }
    envelope["timestampUtc"] = envelope["timestamp"]
    _log.error(json.dumps({"korenet_error": envelope}))
    namespace = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
    if not namespace:
        _log.error(
            json.dumps(
                {
                    "correlationId": correlation_id,
                    "severity": "CRITICAL",
                    "source": SERVICE,
                    "timestamp": envelope["timestamp"],
                    "error": {"code": "ERROR_ROUTING_UNCONFIGURED"},
                }
            )
        )
        return
    try:
        from azure.identity import DefaultAzureCredential
        from azure.servicebus import ServiceBusClient, ServiceBusMessage

        with ServiceBusClient(namespace, DefaultAzureCredential()) as client:
            for topic in (envelope["topic"], "teams-notifications"):
                payload = (
                    envelope
                    if topic == envelope["topic"]
                    else {
                        **envelope,
                        "eventType": "TeamsNotification",
                        "priority": "High",
                        "title": code,
                        "message": message,
                    }
                )
                try:
                    with client.get_topic_sender(topic_name=topic) as sender:
                        sender.send_messages(
                            ServiceBusMessage(
                                json.dumps(payload),
                                content_type="application/json",
                                correlation_id=correlation_id,
                            )
                        )
                except Exception as exc:
                    _log.error(
                        json.dumps(
                            {
                                "correlationId": correlation_id,
                                "severity": "CRITICAL",
                                "source": SERVICE,
                                "timestamp": envelope["timestamp"],
                                "topic": topic,
                                "error": {
                                    "code": "ERROR_ROUTING_FAILED",
                                    "type": type(exc).__name__,
                                },
                            }
                        )
                    )
    except Exception as exc:
        _log.error(
            json.dumps(
                {
                    "correlationId": correlation_id,
                    "severity": "CRITICAL",
                    "source": SERVICE,
                    "timestamp": envelope["timestamp"],
                    "error": {
                        "code": "ERROR_ROUTING_FAILED",
                        "type": type(exc).__name__,
                    },
                }
            )
        )
