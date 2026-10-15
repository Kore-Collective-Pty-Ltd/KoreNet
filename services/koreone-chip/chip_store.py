"""KoreOne chip event store, repository & event publishing."""

from __future__ import annotations

import json
import logging
import os
import struct
import sys
import threading
from contextlib import closing
from datetime import datetime, timezone
from typing import Callable, Dict, List, Optional, Type, TypeVar

from chip_domain import (
    AccessControlSet,
    AppletBlocked,
    AppletInstalled,
    AppletPersonalized,
    AppletUnblocked,
    ChipActivated,
    ChipAttested,
    ChipError,
    ChipProvisioned,
    ChipResumed,
    ChipRevoked,
    ChipSuspended,
    ChipTerminated,
    DomainEvent,
    EsimProfileDisabled,
    EsimProfileEnabled,
    PaymentKeyBound,
    SecurityDomainAdded,
)

_log = logging.getLogger("koreone-chip")
if not _log.handlers:
    logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")

SERVICE = "koreone-chip"
T = TypeVar("T")
_TOKEN_SCOPE = "https://database.windows.net/.default"
_ACCESS_TOKEN_ATTR = 1256
_EVENT_TYPES: Dict[str, Type[DomainEvent]] = {
    cls(
        aggregate_id="",
        correlation_id="",
    ).event_type: cls
    for cls in (
        AccessControlSet,
        AppletBlocked,
        AppletInstalled,
        AppletPersonalized,
        AppletUnblocked,
        ChipActivated,
        ChipAttested,
        ChipProvisioned,
        ChipResumed,
        ChipRevoked,
        ChipSuspended,
        ChipTerminated,
        EsimProfileDisabled,
        EsimProfileEnabled,
        PaymentKeyBound,
        SecurityDomainAdded,
    )
}


def resolve_dsn() -> str:
    return (
        os.getenv("KORENET_SQL_CONNECTION_STRING", "").strip()
        or os.getenv("SQL_CONNECTION_STRING", "").strip()
    )


def normalize_dsn(dsn: str) -> str:
    """Enforce encrypted ODBC Driver 18 DSN and Workload Identity authentication."""
    if not dsn.strip():
        raise ValueError("SQL Server ODBC connection string is required")

    values: Dict[str, tuple[str, str]] = {}
    for segment in dsn.split(";"):
        if not segment.strip():
            continue
        if "=" not in segment:
            raise ValueError("SQL Server connection string contains an invalid segment")
        key, value = segment.split("=", 1)
        normalized_key = key.strip().lower()
        value = value.strip()
        if normalized_key in {
            "uid",
            "user id",
            "userid",
            "username",
            "pwd",
            "password",
        }:
            raise ValueError("SQL Server credentials must use Workload Identity")
        if normalized_key in {
            "trusted_connection",
            "integrated security",
        } and value.lower() in {
            "yes",
            "true",
            "1",
        }:
            raise ValueError("Integrated SQL Server authentication is not permitted")
        if normalized_key in {"encrypt", "encryption"} and value.lower() in {
            "no",
            "false",
            "0",
            "optional",
        }:
            raise ValueError("SQL Server encryption cannot be disabled")
        if normalized_key == "trustservercertificate" and value.lower() in {
            "yes",
            "true",
            "1",
        }:
            raise ValueError("SQL Server certificate validation cannot be disabled")
        values[normalized_key] = (key.strip(), value)

    server = values.get("server") or values.get("data source") or values.get("address")
    database = values.get("database") or values.get("initial catalog")
    if not server or not server[1]:
        raise ValueError("SQL Server connection string must specify a server")
    if not database or not database[1]:
        raise ValueError("SQL Server connection string must specify a database")

    output: List[str] = []
    has_driver = False
    for normalized_key, (key, value) in values.items():
        if normalized_key in {
            "authentication",
            "encrypt",
            "encryption",
            "trustservercertificate",
        }:
            continue
        if normalized_key == "driver":
            if value.strip("{}").lower() != "odbc driver 18 for sql server":
                raise ValueError("KoreOne Chip requires ODBC Driver 18 for SQL Server")
            output.append("Driver={ODBC Driver 18 for SQL Server}")
            has_driver = True
        else:
            output.append(f"{key}={value}")

    if not has_driver:
        output.insert(0, "Driver={ODBC Driver 18 for SQL Server}")
    output.extend(("Encrypt=yes", "TrustServerCertificate=no"))
    return ";".join(output)


def _connect(dsn: str, timeout: int = 10):
    import pyodbc
    from azure.identity import DefaultAzureCredential

    token = DefaultAzureCredential().get_token(_TOKEN_SCOPE).token
    token_bytes = token.encode("utf-16-le")
    token_attributes = {
        _ACCESS_TOKEN_ATTR: struct.pack(
            f"<I{len(token_bytes)}s", len(token_bytes), token_bytes
        )
    }
    return pyodbc.connect(
        normalize_dsn(dsn),
        timeout=timeout,
        autocommit=False,
        attrs_before=token_attributes,
    )


class ConcurrencyError(ChipError):
    """Raised when an append is attempted with a stale expected version."""


class EventStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._streams: Dict[str, List[DomainEvent]] = {}
        self._dsn = resolve_dsn()
        self._require_persistence = (
            os.getenv("KORECHIP_REQUIRE_PERSISTENCE", "").strip().lower() == "true"
        )
        if not self._dsn and self._require_persistence:
            raise RuntimeError(
                "KoreOne Chip requires SQL persistence but no SQL connection string is configured"
            )
        self._sql_ready = False
        if self._dsn:
            try:
                self._validate_schema()
            except Exception as exc:
                emit_error(
                    "infrastructure",
                    "SQL_INIT_FAILED",
                    type(exc).__name__,
                    correlation_id="startup",
                    severity="CRITICAL",
                )
                raise RuntimeError(
                    "KoreOne Chip SQL persistence initialization failed"
                ) from exc
            self._sql_ready = True

    @property
    def backend(self) -> str:
        return "sqlserver" if self._sql_ready else "memory"

    @property
    def persistent(self) -> bool:
        return self._sql_ready

    @property
    def persistence_required(self) -> bool:
        return self._require_persistence

    def _validate_schema(self) -> None:
        with closing(_connect(self._dsn)) as connection:
            connection.cursor().execute(
                "SELECT TOP (0) aggregate_id, version, event_id, event_type, "
                "correlation_id, occurred_at, envelope FROM dbo.chip_events"
            )

    def append(
        self, aggregate_id: str, expected_version: int, events: List[DomainEvent]
    ) -> None:
        if not events:
            return
        if expected_version < 0 or any(
            event.aggregate_id != aggregate_id for event in events
        ):
            raise ValueError("Event stream aggregate and expected version are invalid")
        with self._lock:
            if self._sql_ready:
                self._append_sql(aggregate_id, expected_version, events)
                return
            stream = self._streams.setdefault(aggregate_id, [])
            if len(stream) != expected_version:
                raise ConcurrencyError(
                    f"stale version for {aggregate_id}: expected {expected_version}, "
                    f"store has {len(stream)}"
                )
            stream.extend(events)

    def _append_sql(
        self, aggregate_id: str, expected_version: int, events: List[DomainEvent]
    ) -> None:
        try:
            with closing(_connect(self._dsn)) as connection:
                cursor = connection.cursor()
                row = cursor.execute(
                    "SELECT TOP (1) version FROM dbo.chip_events "
                    "WITH (UPDLOCK, HOLDLOCK) WHERE aggregate_id=? ORDER BY version DESC",
                    aggregate_id,
                ).fetchone()
                current_version = int(row[0]) if row else 0
                if current_version != expected_version:
                    raise ConcurrencyError(
                        f"stale version for {aggregate_id}: expected {expected_version}, "
                        f"store has {current_version}"
                    )
                for offset, event in enumerate(events, start=1):
                    cursor.execute(
                        "INSERT INTO dbo.chip_events "
                        "(aggregate_id, version, event_id, event_type, correlation_id, "
                        "occurred_at, envelope) VALUES (?,?,?,?,?,?,?)",
                        aggregate_id,
                        expected_version + offset,
                        event.event_id,
                        event.event_type,
                        event.correlation_id,
                        event.occurred_at,
                        json.dumps(
                            event.envelope(), separators=(",", ":"), sort_keys=True
                        ),
                    )
                connection.commit()
        except ConcurrencyError:
            raise
        except Exception as exc:
            correlation_id = events[0].correlation_id
            emit_error(
                "infrastructure",
                "SQL_APPEND_FAILED",
                type(exc).__name__,
                correlation_id=correlation_id,
                severity="CRITICAL",
            )
            raise RuntimeError(
                "KoreOne Chip SQL append failed; event was not accepted"
            ) from exc

    def load(self, aggregate_id: str) -> List[DomainEvent]:
        if not self._sql_ready:
            with self._lock:
                return list(self._streams.get(aggregate_id, []))
        try:
            with closing(_connect(self._dsn)) as connection:
                rows = (
                    connection.cursor()
                    .execute(
                        "SELECT envelope FROM dbo.chip_events WHERE aggregate_id=? ORDER BY version",
                        aggregate_id,
                    )
                    .fetchall()
                )
            return [_event_from_envelope(row[0]) for row in rows]
        except Exception as exc:
            emit_error(
                "infrastructure",
                "SQL_LOAD_FAILED",
                type(exc).__name__,
                correlation_id="read",
                severity="CRITICAL",
            )
            raise RuntimeError("KoreOne Chip SQL load failed") from exc

    def all_ids(self) -> List[str]:
        if not self._sql_ready:
            with self._lock:
                return list(self._streams.keys())
        try:
            with closing(_connect(self._dsn)) as connection:
                rows = (
                    connection.cursor()
                    .execute(
                        "SELECT DISTINCT aggregate_id FROM dbo.chip_events ORDER BY aggregate_id"
                    )
                    .fetchall()
                )
            return [str(row[0]) for row in rows]
        except Exception as exc:
            emit_error(
                "infrastructure",
                "SQL_LIST_FAILED",
                type(exc).__name__,
                correlation_id="read",
                severity="CRITICAL",
            )
            raise RuntimeError("KoreOne Chip SQL list failed") from exc


def _event_from_envelope(serialized: str) -> DomainEvent:
    envelope = json.loads(serialized)
    event_type = envelope["eventType"]
    event_class = _EVENT_TYPES.get(event_type)
    if event_class is None:
        raise ValueError(f"unsupported KoreOne Chip event type: {event_type}")
    occurred_at = datetime.fromisoformat(envelope["occurredAt"])
    return event_class(
        aggregate_id=envelope["aggregateId"],
        correlation_id=envelope["correlationId"],
        event_id=envelope["eventId"],
        occurred_at=occurred_at,
        **envelope.get("payload", {}),
    )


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
        for event in events:
            self._publisher.publish(event)

    def append(
        self, aggregate_id: str, new_events: List[DomainEvent], expected_version: int
    ) -> None:
        self._store.append(aggregate_id, expected_version, new_events)
        for event in new_events:
            self._publisher.publish(event)

    def audit_trail(self, aggregate_id: str) -> List[Dict]:
        return [event.envelope() for event in self._store.load(aggregate_id)]


class EventPublisher:
    def __init__(self) -> None:
        self._sb_fqdn = os.getenv("SERVICE_BUS_NAMESPACE_FQDN", "").strip()
        self._topic = os.getenv("KORECHIP_EVENT_TOPIC", "korenet-card-events").strip()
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
        envelope = event.envelope()
        _log.info(json.dumps({"korenet_event": envelope, "service": SERVICE}))
        if self._sender is not None:
            try:
                from azure.servicebus import ServiceBusMessage

                self._sender.send_messages(
                    ServiceBusMessage(
                        json.dumps(envelope),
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
                    "error": {
                        "code": code,
                        "message": message,
                        "category": category,
                    },
                }
            }
        )
    )
