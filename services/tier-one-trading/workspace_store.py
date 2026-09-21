"""Durable operator workspace for Tier One Trading Platform.

The store owns operational records and their immutable audit trail. It does not
submit orders to venues or execute mint, burn, bridge, payment, or settlement.
"""

from __future__ import annotations

import copy
import json
import os
import threading
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

RESOURCE_TYPES = frozenset(
    {
        "watchlists",
        "order-drafts",
        "position-notes",
        "risk-scenarios",
        "custody-work-items",
        "tokenization-work-items",
        "settlement-work-items",
        "audit-notes",
    }
)
ALLOWED_STATUSES = frozenset(
    {"DRAFT", "ACTIVE", "VALIDATED", "REVIEW_REQUIRED", "ARCHIVED", "CANCELLED"}
)
FORBIDDEN_STATUSES = frozenset(
    {"EXECUTED", "FILLED", "MINTED", "BURNED", "BRIDGED", "SETTLED", "PAID"}
)
ORCHESTRATION_COMMANDS = {
    "activate": "ACTIVE",
    "validate": "VALIDATED",
    "request-review": "REVIEW_REQUIRED",
    "cancel": "CANCELLED",
    "reopen": "DRAFT",
}
MAX_PAYLOAD_BYTES = 65_536
_NPGSQL_KEY_MAP = {
    "host": "host",
    "server": "host",
    "port": "port",
    "database": "dbname",
    "username": "user",
    "user id": "user",
    "userid": "user",
    "uid": "user",
    "password": "password",
    "pwd": "password",
    "ssl mode": "sslmode",
    "sslmode": "sslmode",
}


class WorkspaceError(RuntimeError):
    """Base class for fail-closed workspace errors."""


class WorkspaceNotFound(WorkspaceError):
    """Raised when an active workspace record does not exist."""


class WorkspaceConflict(WorkspaceError):
    """Raised on stale versions or conflicting idempotency keys."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _validate_resource_type(resource_type: str) -> str:
    normalized = resource_type.strip().lower()
    if normalized not in RESOURCE_TYPES:
        raise WorkspaceError("UNKNOWN_RESOURCE_TYPE")
    return normalized


def _validate_status(status: object) -> str:
    normalized = str(status or "DRAFT").strip().upper()
    if normalized in FORBIDDEN_STATUSES:
        raise WorkspaceError("FINANCIAL_TERMINAL_STATE_FORBIDDEN")
    if normalized not in ALLOWED_STATUSES:
        raise WorkspaceError("WORKSPACE_STATUS_INVALID")
    return normalized


def _validate_payload(payload: object) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise WorkspaceError("WORKSPACE_DATA_INVALID")
    try:
        encoded = json.dumps(payload, separators=(",", ":"), default=str).encode()
    except (TypeError, ValueError) as error:
        raise WorkspaceError("WORKSPACE_DATA_INVALID") from error
    if len(encoded) > MAX_PAYLOAD_BYTES:
        raise WorkspaceError("WORKSPACE_DATA_TOO_LARGE")
    return copy.deepcopy(payload)


def _split_npgsql_connection_string(dsn: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    quote = ""
    index = 0
    while index < len(dsn):
        character = dsn[index]
        if quote:
            if character == quote:
                if index + 1 < len(dsn) and dsn[index + 1] == quote:
                    current.append(character)
                    index += 1
                else:
                    quote = ""
            else:
                current.append(character)
        elif character in {"'", '"'}:
            quote = character
        elif character == ";":
            parts.append("".join(current))
            current = []
        else:
            current.append(character)
        index += 1
    if quote:
        raise WorkspaceError("WORKSPACE_PERSISTENCE_DSN_INVALID")
    parts.append("".join(current))
    return parts


def _normalize_postgres_dsn(dsn: str) -> str:
    normalized = dsn.strip()
    first_segment = normalized.split(";", 1)[0].lower()
    if "://" in normalized or not any(
        first_segment.startswith(f"{key}=") for key in ("host", "server")
    ):
        return normalized

    parameters: dict[str, str] = {}
    for segment in _split_npgsql_connection_string(normalized):
        if not segment.strip():
            continue
        raw_key, separator, raw_value = segment.partition("=")
        if not separator:
            raise WorkspaceError("WORKSPACE_PERSISTENCE_DSN_INVALID")
        mapped_key = _NPGSQL_KEY_MAP.get(raw_key.strip().lower())
        if mapped_key and raw_value.strip():
            value = raw_value.strip()
            if mapped_key == "sslmode":
                compact = value.lower().replace(" ", "").replace("-", "")
                value = {
                    "disable": "disable",
                    "allow": "allow",
                    "prefer": "prefer",
                    "require": "require",
                    "verifyca": "verify-ca",
                    "verifyfull": "verify-full",
                }.get(compact, "require")
            parameters[mapped_key] = value

    if not {"host", "dbname", "user"}.issubset(parameters):
        raise WorkspaceError("WORKSPACE_PERSISTENCE_DSN_INVALID")
    parameters.setdefault("sslmode", "require")

    from psycopg.conninfo import make_conninfo

    return make_conninfo(**parameters)


@dataclass(frozen=True)
class WorkspaceRecord:
    record_id: str
    resource_type: str
    title: str
    status: str
    data: dict[str, Any]
    version: int
    created_by: str
    updated_by: str
    created_at: str
    updated_at: str

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class WorkspaceStore:
    def __init__(
        self, dsn: str | None = None, *, require_persistence: bool | None = None
    ):
        self._dsn = (
            dsn
            if dsn is not None
            else os.getenv("KORENET_PG_CONNECTION_STRING", "").strip()
        )
        if require_persistence is None:
            require_persistence = (
                os.getenv("TIER_ONE_REQUIRE_PERSISTENCE", "false").lower() == "true"
            )
        self._require_persistence = require_persistence
        self._lock = threading.RLock()
        self._records: dict[str, WorkspaceRecord] = {}
        self._events: dict[str, list[dict[str, Any]]] = {}
        self._idempotency: dict[str, tuple[str, str]] = {}
        self._pg_ready = False
        if self._dsn:
            self._init_postgres()
        elif self._require_persistence:
            raise WorkspaceError("WORKSPACE_PERSISTENCE_REQUIRED")

    @property
    def durable(self) -> bool:
        return self._pg_ready

    @property
    def backend(self) -> str:
        return "postgresql" if self._pg_ready else "memory"

    def _init_postgres(self) -> None:
        try:
            import psycopg

            with psycopg.connect(_normalize_postgres_dsn(self._dsn)) as connection:
                connection.execute("CREATE SCHEMA IF NOT EXISTS tier_one")
                connection.execute(
                    """CREATE TABLE IF NOT EXISTS tier_one.workspace_records (
                           record_id UUID PRIMARY KEY,
                           resource_type TEXT NOT NULL,
                           title TEXT NOT NULL,
                           status TEXT NOT NULL,
                           data JSONB NOT NULL,
                           version INTEGER NOT NULL,
                           created_by TEXT NOT NULL,
                           updated_by TEXT NOT NULL,
                           created_at TIMESTAMPTZ NOT NULL,
                           updated_at TIMESTAMPTZ NOT NULL,
                           deleted_at TIMESTAMPTZ NULL)"""
                )
                connection.execute(
                    """CREATE TABLE IF NOT EXISTS tier_one.workspace_events (
                           event_id UUID PRIMARY KEY,
                           record_id UUID NOT NULL,
                           version INTEGER NOT NULL,
                           event_type TEXT NOT NULL,
                           correlation_id UUID NOT NULL,
                           causation_id UUID NOT NULL,
                           actor TEXT NOT NULL,
                           idempotency_key TEXT NOT NULL UNIQUE,
                           occurred_at TIMESTAMPTZ NOT NULL,
                           payload JSONB NOT NULL,
                           UNIQUE (record_id, version))"""
                )
                connection.commit()
            self._pg_ready = True
        except Exception as error:
            if self._require_persistence:
                raise WorkspaceError("WORKSPACE_PERSISTENCE_INIT_FAILED") from error

    def create(
        self,
        resource_type: str,
        title: str,
        status: object,
        data: object,
        actor: str,
        correlation_id: str,
        causation_id: str,
        idempotency_key: str,
    ) -> WorkspaceRecord:
        resource_type = _validate_resource_type(resource_type)
        title = title.strip()
        if not title or len(title) > 200:
            raise WorkspaceError("WORKSPACE_TITLE_INVALID")
        status_value = _validate_status(status)
        data_value = _validate_payload(data)
        if self._pg_ready:
            return self._create_postgres(
                resource_type,
                title,
                status_value,
                data_value,
                actor,
                correlation_id,
                causation_id,
                idempotency_key,
            )
        with self._lock:
            replay = self._replay_memory(idempotency_key, "created")
            if replay:
                return replay
            now = _utcnow().isoformat()
            record = WorkspaceRecord(
                record_id=str(uuid.uuid4()),
                resource_type=resource_type,
                title=title,
                status=status_value,
                data=data_value,
                version=1,
                created_by=actor,
                updated_by=actor,
                created_at=now,
                updated_at=now,
            )
            self._records[record.record_id] = record
            self._append_memory_event(
                record, "created", actor, correlation_id, causation_id, idempotency_key
            )
            return copy.deepcopy(record)

    def list(self, resource_type: str) -> list[WorkspaceRecord]:
        resource_type = _validate_resource_type(resource_type)
        if self._pg_ready:
            return self._list_postgres(resource_type)
        with self._lock:
            return [
                copy.deepcopy(record)
                for record in sorted(
                    self._records.values(),
                    key=lambda item: item.updated_at,
                    reverse=True,
                )
                if record.resource_type == resource_type
            ]

    def get(self, resource_type: str, record_id: str) -> WorkspaceRecord:
        resource_type = _validate_resource_type(resource_type)
        if self._pg_ready:
            return self._get_postgres(resource_type, record_id)
        with self._lock:
            record = self._records.get(record_id)
            if record is None or record.resource_type != resource_type:
                raise WorkspaceNotFound("WORKSPACE_RECORD_NOT_FOUND")
            return copy.deepcopy(record)

    def update(
        self,
        resource_type: str,
        record_id: str,
        expected_version: int,
        changes: dict[str, Any],
        actor: str,
        correlation_id: str,
        causation_id: str,
        idempotency_key: str,
        *,
        operation: str = "updated",
        event_context: dict[str, Any] | None = None,
    ) -> WorkspaceRecord:
        if operation not in {"updated", "orchestrated"}:
            raise WorkspaceError("WORKSPACE_OPERATION_INVALID")
        resource_type = _validate_resource_type(resource_type)
        if self._pg_ready:
            return self._update_postgres(
                resource_type,
                record_id,
                expected_version,
                changes,
                actor,
                correlation_id,
                causation_id,
                idempotency_key,
                operation,
                event_context,
            )
        with self._lock:
            replay = self._replay_memory(idempotency_key, operation)
            if replay:
                return replay
            current = self.get(resource_type, record_id)
            if current.version != expected_version:
                raise WorkspaceConflict("WORKSPACE_VERSION_CONFLICT")
            title = str(changes.get("title", current.title)).strip()
            if not title or len(title) > 200:
                raise WorkspaceError("WORKSPACE_TITLE_INVALID")
            status = _validate_status(changes.get("status", current.status))
            data = _validate_payload(changes.get("data", current.data))
            updated = WorkspaceRecord(
                **{
                    **current.as_dict(),
                    "title": title,
                    "status": status,
                    "data": data,
                    "version": current.version + 1,
                    "updated_by": actor,
                    "updated_at": _utcnow().isoformat(),
                }
            )
            self._records[record_id] = updated
            self._append_memory_event(
                updated,
                operation,
                actor,
                correlation_id,
                causation_id,
                idempotency_key,
                event_context,
            )
            return copy.deepcopy(updated)

    def orchestrate(
        self,
        resource_type: str,
        record_id: str,
        expected_version: int,
        command: str,
        actor: str,
        correlation_id: str,
        causation_id: str,
        idempotency_key: str,
    ) -> WorkspaceRecord:
        normalized_command = command.strip().lower()
        target_status = ORCHESTRATION_COMMANDS.get(normalized_command)
        if target_status is None:
            raise WorkspaceError("ORCHESTRATION_COMMAND_INVALID")
        return self.update(
            resource_type,
            record_id,
            expected_version,
            {"status": target_status},
            actor,
            correlation_id,
            causation_id,
            idempotency_key,
            operation="orchestrated",
            event_context={
                "command": normalized_command,
                "targetStatus": target_status,
            },
        )

    def delete(
        self,
        resource_type: str,
        record_id: str,
        expected_version: int,
        actor: str,
        correlation_id: str,
        causation_id: str,
        idempotency_key: str,
    ) -> WorkspaceRecord:
        resource_type = _validate_resource_type(resource_type)
        if self._pg_ready:
            return self._delete_postgres(
                resource_type,
                record_id,
                expected_version,
                actor,
                correlation_id,
                causation_id,
                idempotency_key,
            )
        with self._lock:
            replay = self._replay_memory(idempotency_key, "deleted")
            if replay:
                return replay
            current = self.get(resource_type, record_id)
            if current.version != expected_version:
                raise WorkspaceConflict("WORKSPACE_VERSION_CONFLICT")
            deleted = WorkspaceRecord(
                **{
                    **current.as_dict(),
                    "status": "ARCHIVED",
                    "version": current.version + 1,
                    "updated_by": actor,
                    "updated_at": _utcnow().isoformat(),
                }
            )
            del self._records[record_id]
            self._append_memory_event(
                deleted, "deleted", actor, correlation_id, causation_id, idempotency_key
            )
            return copy.deepcopy(deleted)

    def audit(self, record_id: str) -> list[dict[str, Any]]:
        if self._pg_ready:
            return self._audit_postgres(record_id)
        with self._lock:
            return copy.deepcopy(self._events.get(record_id, []))

    def _event(
        self,
        record: WorkspaceRecord,
        operation: str,
        actor: str,
        correlation_id: str,
        causation_id: str,
        idempotency_key: str,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        event = {
            "eventId": str(uuid.uuid4()),
            "eventType": f"tier_one.workspace.{operation}",
            "recordId": record.record_id,
            "resourceType": record.resource_type,
            "version": record.version,
            "correlationId": correlation_id,
            "causationId": causation_id,
            "timestampUtc": _utcnow().isoformat(),
            "actor": actor,
            "idempotencyKey": idempotency_key,
            "record": record.as_dict(),
        }
        if context:
            event["context"] = copy.deepcopy(context)
        return event

    def _append_memory_event(
        self,
        record: WorkspaceRecord,
        operation: str,
        actor: str,
        correlation_id: str,
        causation_id: str,
        idempotency_key: str,
        context: dict[str, Any] | None = None,
    ) -> None:
        event = self._event(
            record,
            operation,
            actor,
            correlation_id,
            causation_id,
            idempotency_key,
            context,
        )
        self._events.setdefault(record.record_id, []).append(event)
        self._idempotency[idempotency_key] = (operation, record.record_id)

    def _replay_memory(
        self, idempotency_key: str, operation: str
    ) -> WorkspaceRecord | None:
        existing = self._idempotency.get(idempotency_key)
        if existing is None:
            return None
        previous_operation, record_id = existing
        if previous_operation != operation:
            raise WorkspaceConflict("IDEMPOTENCY_KEY_REUSED")
        events = self._events.get(record_id, [])
        return WorkspaceRecord(**events[-1]["record"])

    def _connect(self):
        import psycopg

        return psycopg.connect(self._dsn)

    @staticmethod
    def _record_from_row(row: tuple[Any, ...]) -> WorkspaceRecord:
        return WorkspaceRecord(
            record_id=str(row[0]),
            resource_type=str(row[1]),
            title=str(row[2]),
            status=str(row[3]),
            data=dict(row[4]),
            version=int(row[5]),
            created_by=str(row[6]),
            updated_by=str(row[7]),
            created_at=row[8].isoformat(),
            updated_at=row[9].isoformat(),
        )

    def _idempotent_postgres(
        self, connection: Any, key: str, operation: str
    ) -> WorkspaceRecord | None:
        row = connection.execute(
            "SELECT event_type, payload->'record' FROM tier_one.workspace_events WHERE idempotency_key = %s",
            (key,),
        ).fetchone()
        if row is None:
            return None
        if row[0] != f"tier_one.workspace.{operation}":
            raise WorkspaceConflict("IDEMPOTENCY_KEY_REUSED")
        return WorkspaceRecord(**dict(row[1]))

    def _insert_event(self, connection: Any, event: dict[str, Any]) -> None:
        connection.execute(
            """INSERT INTO tier_one.workspace_events
                   (event_id, record_id, version, event_type, correlation_id, causation_id,
                    actor, idempotency_key, occurred_at, payload)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb)""",
            (
                event["eventId"],
                event["recordId"],
                event["version"],
                event["eventType"],
                event["correlationId"],
                event["causationId"],
                event["actor"],
                event["idempotencyKey"],
                event["timestampUtc"],
                json.dumps(event),
            ),
        )

    def _create_postgres(
        self,
        resource_type: str,
        title: str,
        status: str,
        data: dict[str, Any],
        actor: str,
        correlation_id: str,
        causation_id: str,
        key: str,
    ) -> WorkspaceRecord:
        with self._connect() as connection:
            replay = self._idempotent_postgres(connection, key, "created")
            if replay:
                return replay
            now = _utcnow()
            record = WorkspaceRecord(
                str(uuid.uuid4()),
                resource_type,
                title,
                status,
                data,
                1,
                actor,
                actor,
                now.isoformat(),
                now.isoformat(),
            )
            connection.execute(
                """INSERT INTO tier_one.workspace_records
                       (record_id, resource_type, title, status, data, version, created_by,
                        updated_by, created_at, updated_at)
                   VALUES (%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s)""",
                (
                    record.record_id,
                    resource_type,
                    title,
                    status,
                    json.dumps(data),
                    1,
                    actor,
                    actor,
                    now,
                    now,
                ),
            )
            self._insert_event(
                connection,
                self._event(
                    record, "created", actor, correlation_id, causation_id, key
                ),
            )
            connection.commit()
            return record

    def _list_postgres(self, resource_type: str) -> list[WorkspaceRecord]:
        with self._connect() as connection:
            rows = connection.execute(
                """SELECT record_id, resource_type, title, status, data, version,
                          created_by, updated_by, created_at, updated_at
                   FROM tier_one.workspace_records
                   WHERE resource_type = %s AND deleted_at IS NULL ORDER BY updated_at DESC""",
                (resource_type,),
            ).fetchall()
        return [self._record_from_row(row) for row in rows]

    def _get_postgres(self, resource_type: str, record_id: str) -> WorkspaceRecord:
        with self._connect() as connection:
            row = self._get_postgres_row(connection, resource_type, record_id)
        if row is None:
            raise WorkspaceNotFound("WORKSPACE_RECORD_NOT_FOUND")
        return self._record_from_row(row)

    @staticmethod
    def _get_postgres_row(connection: Any, resource_type: str, record_id: str):
        return connection.execute(
            """SELECT record_id, resource_type, title, status, data, version,
                      created_by, updated_by, created_at, updated_at
               FROM tier_one.workspace_records
               WHERE record_id = %s AND resource_type = %s AND deleted_at IS NULL""",
            (record_id, resource_type),
        ).fetchone()

    def _update_postgres(
        self,
        resource_type: str,
        record_id: str,
        expected_version: int,
        changes: dict[str, Any],
        actor: str,
        correlation_id: str,
        causation_id: str,
        key: str,
        operation: str,
        event_context: dict[str, Any] | None,
    ) -> WorkspaceRecord:
        with self._connect() as connection:
            replay = self._idempotent_postgres(connection, key, operation)
            if replay:
                return replay
            connection.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))", (record_id,)
            )
            current_row = self._get_postgres_row(connection, resource_type, record_id)
            if current_row is None:
                raise WorkspaceNotFound("WORKSPACE_RECORD_NOT_FOUND")
            current = self._record_from_row(current_row)
            if current.version != expected_version:
                raise WorkspaceConflict("WORKSPACE_VERSION_CONFLICT")
            title = str(changes.get("title", current.title)).strip()
            if not title or len(title) > 200:
                raise WorkspaceError("WORKSPACE_TITLE_INVALID")
            status = _validate_status(changes.get("status", current.status))
            data = _validate_payload(changes.get("data", current.data))
            now = _utcnow()
            updated = WorkspaceRecord(
                current.record_id,
                resource_type,
                title,
                status,
                data,
                current.version + 1,
                current.created_by,
                actor,
                current.created_at,
                now.isoformat(),
            )
            changed = connection.execute(
                """UPDATE tier_one.workspace_records SET title=%s, status=%s, data=%s::jsonb,
                          version=%s, updated_by=%s, updated_at=%s
                   WHERE record_id=%s AND resource_type=%s AND version=%s AND deleted_at IS NULL""",
                (
                    title,
                    status,
                    json.dumps(data),
                    updated.version,
                    actor,
                    now,
                    record_id,
                    resource_type,
                    expected_version,
                ),
            ).rowcount
            if changed != 1:
                raise WorkspaceConflict("WORKSPACE_VERSION_CONFLICT")
            self._insert_event(
                connection,
                self._event(
                    updated,
                    operation,
                    actor,
                    correlation_id,
                    causation_id,
                    key,
                    event_context,
                ),
            )
            connection.commit()
            return updated

    def _delete_postgres(
        self,
        resource_type: str,
        record_id: str,
        expected_version: int,
        actor: str,
        correlation_id: str,
        causation_id: str,
        key: str,
    ) -> WorkspaceRecord:
        with self._connect() as connection:
            replay = self._idempotent_postgres(connection, key, "deleted")
            if replay:
                return replay
            connection.execute(
                "SELECT pg_advisory_xact_lock(hashtext(%s))", (record_id,)
            )
            current_row = self._get_postgres_row(connection, resource_type, record_id)
            if current_row is None:
                raise WorkspaceNotFound("WORKSPACE_RECORD_NOT_FOUND")
            current = self._record_from_row(current_row)
            if current.version != expected_version:
                raise WorkspaceConflict("WORKSPACE_VERSION_CONFLICT")
            now = _utcnow()
            deleted = WorkspaceRecord(
                current.record_id,
                resource_type,
                current.title,
                "ARCHIVED",
                current.data,
                current.version + 1,
                current.created_by,
                actor,
                current.created_at,
                now.isoformat(),
            )
            changed = connection.execute(
                """UPDATE tier_one.workspace_records SET status='ARCHIVED', version=%s,
                          updated_by=%s, updated_at=%s, deleted_at=%s
                   WHERE record_id=%s AND resource_type=%s AND version=%s AND deleted_at IS NULL""",
                (
                    deleted.version,
                    actor,
                    now,
                    now,
                    record_id,
                    resource_type,
                    expected_version,
                ),
            ).rowcount
            if changed != 1:
                raise WorkspaceConflict("WORKSPACE_VERSION_CONFLICT")
            self._insert_event(
                connection,
                self._event(
                    deleted, "deleted", actor, correlation_id, causation_id, key
                ),
            )
            connection.commit()
            return deleted

    def _audit_postgres(self, record_id: str) -> list[dict[str, Any]]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM tier_one.workspace_events WHERE record_id=%s ORDER BY version",
                (record_id,),
            ).fetchall()
        return [dict(row[0]) for row in rows]
