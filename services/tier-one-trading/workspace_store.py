"""Durable operator workspace for Tier One Trading Platform.

The store owns operational records and their immutable audit trail. It does not
submit orders to venues or execute mint, burn, bridge, payment, or settlement.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import struct
import threading
import time
import uuid
from contextlib import closing, contextmanager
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


def _odbc_dsn(dsn: str) -> str:
    """Normalise an ADO.NET-style connection string for pyodbc.

    Secrets store the canonical SqlClient string (Server=/Database=/User Id=/
    Authentication=Active Directory Service Principal). The ODBC driver wants
    DRIVER=, SERVER=tcp:..., UID/PWD, compact Authentication spellings, and
    yes/no booleans. Already-ODBC strings (DRIVER= present) keep their driver
    but are still normalised, so User Id/Password reach the Entra token path.
    """
    pairs = {}
    for part in dsn.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            pairs[k.strip().lower()] = v.strip()
    if "driver" not in pairs:
        pairs["driver"] = "{ODBC Driver 18 for SQL Server}"
    server = pairs.pop("data source", None) or pairs.get("server")
    if server:
        if server.lower().startswith("tcp:"):
            server = server[4:]
        if "," not in server:
            port = pairs.pop("port", None)
            server = f"{server},{port or '1433'}"
        pairs["server"] = f"tcp:{server}"
    pairs.pop("port", None)
    for src, dst in (
        ("user id", "uid"),
        ("username", "uid"),
        ("user", "uid"),
        ("password", "pwd"),
        ("initial catalog", "database"),
    ):
        if src in pairs and dst not in pairs:
            pairs[dst] = pairs.pop(src)
    auth = pairs.get("authentication", "").lower().replace(" ", "")
    if auth in ("activedirectoryserviceprincipal", "activedirectorydefault"):
        pairs["authentication"] = "ActiveDirectoryServicePrincipal"
    for key in ("encrypt", "trustservercertificate"):
        v = pairs.get(key, "").lower()
        if v in ("true", "mandatory", "strict"):
            pairs[key] = "yes"
        elif v in ("false", "optional"):
            pairs[key] = "no"
    pairs.setdefault("encrypt", "yes")
    return ";".join(f"{k}={v}" for k, v in pairs.items())


_ENTRA_LOCK = threading.Lock()
_ENTRA_TOKEN: dict[str, Any] = {"token": None, "expires_on": 0.0}
_SQL_ACCESS_TOKEN_ATTR = 1256


def _entra_token_attrs(uid: str | None, pwd: str | None) -> dict[int, bytes]:
    """SQL_COPT_SS_ACCESS_TOKEN attrs; token cached until 5 min before expiry.

    ActiveDirectory* ODBC auth modes hang against this server (HYT00). The fleet
    pattern is to fetch the token via azure-identity and pass it in attrs_before:
    ClientSecretCredential when SP creds exist in the DSN/env, else
    DefaultAzureCredential (Workload Identity in-cluster).
    """
    with _ENTRA_LOCK:
        if (
            _ENTRA_TOKEN["token"] is None
            or time.time() > _ENTRA_TOKEN["expires_on"] - 300
        ):
            if uid and pwd:
                from azure.identity import ClientSecretCredential

                credential = ClientSecretCredential(
                    tenant_id=os.environ["AZURE_TENANT_ID"],
                    client_id=uid,
                    client_secret=pwd,
                )
            else:
                from azure.identity import DefaultAzureCredential

                credential = DefaultAzureCredential(
                    exclude_interactive_browser_credential=True
                )
            access = credential.get_token("https://database.windows.net/.default")
            _ENTRA_TOKEN["token"] = access.token
            _ENTRA_TOKEN["expires_on"] = access.expires_on
        token = _ENTRA_TOKEN["token"]
    exptoken = b"".join(bytes([b, 0]) for b in token.encode())
    return {
        _SQL_ACCESS_TOKEN_ATTR: struct.pack(
            f"<i{len(exptoken)}s", len(exptoken), exptoken
        )
    }


def _validate_payload(payload: object) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise WorkspaceError("WORKSPACE_DATA_INVALID")
    try:
        encoded = json.dumps(
            payload, separators=(",", ":"), default=str, allow_nan=False
        ).encode()
    except (TypeError, ValueError) as error:
        raise WorkspaceError("WORKSPACE_DATA_INVALID") from error
    if len(encoded) > MAX_PAYLOAD_BYTES:
        raise WorkspaceError("WORKSPACE_DATA_TOO_LARGE")
    return copy.deepcopy(payload)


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
        self,
        dsn: str | None = None,
        *,
        require_persistence: bool | None = None,
        tenant_id: str | None = None,
    ):
        self._dsn = (
            dsn
            if dsn is not None
            else os.getenv("KORENET_SQL_CONNECTION_STRING", "").strip()
        )
        self._tenant_id = tenant_id or os.getenv("TIER_ONE_TENANT_ID", "").strip()
        if self._dsn:
            try:
                self._tenant_id = str(uuid.UUID(self._tenant_id))
            except (ValueError, AttributeError) as error:
                raise WorkspaceError("WORKSPACE_TENANT_REQUIRED") from error
        if require_persistence is None:
            require_persistence = (
                os.getenv("TIER_ONE_REQUIRE_PERSISTENCE", "false").lower() == "true"
            )
        self._require_persistence = require_persistence
        self._lock = threading.RLock()
        self._records: dict[str, WorkspaceRecord] = {}
        self._events: dict[str, list[dict[str, Any]]] = {}
        self._idempotency: dict[str, dict[str, Any]] = {}
        self._sql_ready = False
        if self._dsn:
            self._init_sqlserver()
        elif self._require_persistence:
            raise WorkspaceError("WORKSPACE_PERSISTENCE_REQUIRED")

    @property
    def durable(self) -> bool:
        return self._sql_ready

    @property
    def backend(self) -> str:
        return "sqlserver" if self._sql_ready else "memory"

    def _init_sqlserver(self) -> None:
        try:
            with closing(self._connect()) as connection:
                connection.execute(
                    """SELECT TOP (0) tenant_id, record_id, resource_type, title, status,
                       data, version, created_by, updated_by, created_at, updated_at, deleted_at
                       FROM tier_one.workspace_records"""
                ).fetchall()
                connection.execute(
                    """SELECT TOP (0) tenant_id, event_id, record_id, version, event_type,
                       correlation_id, causation_id, actor, idempotency_key, occurred_at, payload
                       FROM tier_one.workspace_events"""
                ).fetchall()
            self._sql_ready = True
        except Exception as error:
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
        if self._sql_ready:
            return self._create_sqlserver(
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
            replay = self._replay_memory(idempotency_key, "created", resource_type)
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
        if self._sql_ready:
            return self._list_sqlserver(resource_type)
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
        if self._sql_ready:
            return self._get_sqlserver(resource_type, record_id)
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
        if self._sql_ready:
            return self._update_sqlserver(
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
            replay = self._replay_memory(
                idempotency_key, operation, resource_type, record_id
            )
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
        if self._sql_ready:
            return self._delete_sqlserver(
                resource_type,
                record_id,
                expected_version,
                actor,
                correlation_id,
                causation_id,
                idempotency_key,
            )
        with self._lock:
            replay = self._replay_memory(
                idempotency_key, "deleted", resource_type, record_id
            )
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
        if self._sql_ready:
            return self._audit_sqlserver(record_id)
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
            "tenantId": self._tenant_id,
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
        self._idempotency[idempotency_key] = event

    def _replay_memory(
        self,
        idempotency_key: str,
        operation: str,
        resource_type: str,
        record_id: str | None = None,
    ) -> WorkspaceRecord | None:
        self._validate_key(idempotency_key)
        existing = self._idempotency.get(idempotency_key)
        if existing is None:
            return None
        if (
            existing["eventType"] != f"tier_one.workspace.{operation}"
            or existing["resourceType"] != resource_type
            or (record_id is not None and existing["recordId"] != record_id)
        ):
            raise WorkspaceConflict("IDEMPOTENCY_KEY_REUSED")
        return WorkspaceRecord(**copy.deepcopy(existing["record"]))

    @staticmethod
    def _validate_key(key: str) -> None:
        if (
            not isinstance(key, str)
            or not key.strip()
            or len(key.encode("utf-16-le")) > 400
        ):
            raise WorkspaceError("IDEMPOTENCY_KEY_INVALID")

    def _connect(self):
        import pyodbc

        normalized = _odbc_dsn(self._dsn)
        pairs = {}
        for part in normalized.split(";"):
            if "=" in part:
                k, v = part.split("=", 1)
                pairs[k.strip().lower()] = v.strip()
        auth = pairs.get("authentication", "")
        azure_host = "database.windows.net" in pairs.get("server", "").lower()
        use_token = bool(auth) or (azure_host and "pwd" not in pairs)
        if not use_token:
            return pyodbc.connect(normalized, timeout=10, autocommit=False)
        pairs.pop("authentication", None)
        uid = pairs.pop("uid", None)
        pwd = pairs.pop("pwd", None)
        dsn = ";".join(f"{k}={v}" for k, v in pairs.items())
        return pyodbc.connect(
            dsn,
            timeout=10,
            autocommit=False,
            attrs_before=_entra_token_attrs(uid, pwd),
        )

    @contextmanager
    def _transaction(self):
        try:
            with closing(self._connect()) as connection:
                connection.timeout = 30
                try:
                    connection.execute("SET XACT_ABORT ON")
                    yield connection
                    connection.commit()
                except BaseException:
                    connection.rollback()
                    raise
        except WorkspaceError:
            raise
        except Exception as error:
            raise WorkspaceError("WORKSPACE_PERSISTENCE_FAILED") from error

    def _lock_sqlserver(self, connection: Any, kind: str, value: str) -> None:
        resource = (
            "tier-one:"
            + self._tenant_id
            + ":"
            + kind
            + ":"
            + hashlib.sha256(value.encode()).hexdigest()
        )
        result = connection.execute(
            """DECLARE @result int;
               EXEC @result = sys.sp_getapplock @Resource=?, @LockMode='Exclusive',
                    @LockOwner='Transaction', @LockTimeout=10000;
               SELECT @result""",
            (resource,),
        ).fetchone()
        if result is None or result[0] < 0:
            raise WorkspaceConflict("WORKSPACE_LOCK_UNAVAILABLE")

    @staticmethod
    def _record_from_row(row: tuple[Any, ...]) -> WorkspaceRecord:
        return WorkspaceRecord(
            record_id=str(uuid.UUID(str(row[0]))),
            resource_type=str(row[1]),
            title=str(row[2]),
            status=str(row[3]),
            data=json.loads(row[4]),
            version=int(row[5]),
            created_by=str(row[6]),
            updated_by=str(row[7]),
            created_at=str(row[8]),
            updated_at=str(row[9]),
        )

    def _idempotent_sqlserver(
        self,
        connection: Any,
        key: str,
        operation: str,
        resource_type: str,
        record_id: str | None = None,
    ) -> WorkspaceRecord | None:
        self._validate_key(key)
        self._lock_sqlserver(connection, "idempotency", key)
        row = connection.execute(
            "SELECT event_type, payload FROM tier_one.workspace_events WHERE tenant_id = ? AND idempotency_key = ?",
            (self._tenant_id, key),
        ).fetchone()
        if row is None:
            return None
        event = json.loads(row[1])
        if (
            row[0] != f"tier_one.workspace.{operation}"
            or event["tenantId"] != self._tenant_id
            or event["resourceType"] != resource_type
            or (record_id is not None and event["recordId"] != record_id)
        ):
            raise WorkspaceConflict("IDEMPOTENCY_KEY_REUSED")
        return WorkspaceRecord(**event["record"])

    def _insert_event(self, connection: Any, event: dict[str, Any]) -> None:
        connection.execute(
            """INSERT INTO tier_one.workspace_events
                   (tenant_id, event_id, record_id, version, event_type, correlation_id, causation_id,
                    actor, idempotency_key, occurred_at, payload)
                    VALUES (?,?,?,?,?,?,?,?,?,CAST(? AS datetimeoffset(7)),?)""",
            (
                self._tenant_id,
                event["eventId"],
                event["recordId"],
                event["version"],
                event["eventType"],
                event["correlationId"],
                event["causationId"],
                event["actor"],
                event["idempotencyKey"],
                event["timestampUtc"],
                json.dumps(event, default=str, allow_nan=False),
            ),
        )

    def _create_sqlserver(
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
        with self._transaction() as connection:
            replay = self._idempotent_sqlserver(
                connection, key, "created", resource_type
            )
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
                       (tenant_id, record_id, resource_type, title, status, data, version, created_by,
                        updated_by, created_at, updated_at)
                         VALUES (?,?,?,?,?,?,?,?,?,CAST(? AS datetimeoffset(7)),CAST(? AS datetimeoffset(7)))""",
                (
                    self._tenant_id,
                    record.record_id,
                    resource_type,
                    title,
                    status,
                    json.dumps(data, default=str, allow_nan=False),
                    1,
                    actor,
                    actor,
                    now.isoformat(),
                    now.isoformat(),
                ),
            )
            self._insert_event(
                connection,
                self._event(
                    record, "created", actor, correlation_id, causation_id, key
                ),
            )
            return record

    def _list_sqlserver(self, resource_type: str) -> list[WorkspaceRecord]:
        with self._transaction() as connection:
            rows = connection.execute(
                """SELECT record_id, resource_type, title, status, data, version,
                          created_by, updated_by, CONVERT(varchar(40), created_at, 127), CONVERT(varchar(40), updated_at, 127)
                   FROM tier_one.workspace_records
                         WHERE tenant_id = ? AND resource_type = ? AND deleted_at IS NULL ORDER BY updated_at DESC, record_id""",
                (self._tenant_id, resource_type),
            ).fetchall()
        return [self._record_from_row(row) for row in rows]

    def _get_sqlserver(self, resource_type: str, record_id: str) -> WorkspaceRecord:
        with self._transaction() as connection:
            row = self._get_sqlserver_row(connection, resource_type, record_id)
        if row is None:
            raise WorkspaceNotFound("WORKSPACE_RECORD_NOT_FOUND")
        return self._record_from_row(row)

    def _get_sqlserver_row(self, connection: Any, resource_type: str, record_id: str):
        return connection.execute(
            """SELECT record_id, resource_type, title, status, data, version,
                      created_by, updated_by, CONVERT(varchar(40), created_at, 127), CONVERT(varchar(40), updated_at, 127)
               FROM tier_one.workspace_records
                    WHERE tenant_id = ? AND record_id = ? AND resource_type = ? AND deleted_at IS NULL""",
            (self._tenant_id, record_id, resource_type),
        ).fetchone()

    def _update_sqlserver(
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
        with self._transaction() as connection:
            replay = self._idempotent_sqlserver(
                connection, key, operation, resource_type, record_id
            )
            if replay:
                return replay
            self._lock_sqlserver(connection, "record", record_id)
            current_row = self._get_sqlserver_row(connection, resource_type, record_id)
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
                """UPDATE tier_one.workspace_records SET title=?, status=?, data=?,
                         version=?, updated_by=?, updated_at=CAST(? AS datetimeoffset(7))
                     WHERE tenant_id=? AND record_id=? AND resource_type=? AND version=? AND deleted_at IS NULL""",
                (
                    title,
                    status,
                    json.dumps(data, default=str, allow_nan=False),
                    updated.version,
                    actor,
                    now.isoformat(),
                    self._tenant_id,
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
            return updated

    def _delete_sqlserver(
        self,
        resource_type: str,
        record_id: str,
        expected_version: int,
        actor: str,
        correlation_id: str,
        causation_id: str,
        key: str,
    ) -> WorkspaceRecord:
        with self._transaction() as connection:
            replay = self._idempotent_sqlserver(
                connection, key, "deleted", resource_type, record_id
            )
            if replay:
                return replay
            self._lock_sqlserver(connection, "record", record_id)
            current_row = self._get_sqlserver_row(connection, resource_type, record_id)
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
                """UPDATE tier_one.workspace_records SET status='ARCHIVED', version=?,
                         updated_by=?, updated_at=CAST(? AS datetimeoffset(7)), deleted_at=CAST(? AS datetimeoffset(7))
                     WHERE tenant_id=? AND record_id=? AND resource_type=? AND version=? AND deleted_at IS NULL""",
                (
                    deleted.version,
                    actor,
                    now.isoformat(),
                    now.isoformat(),
                    self._tenant_id,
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
            return deleted

    def _audit_sqlserver(self, record_id: str) -> list[dict[str, Any]]:
        with self._transaction() as connection:
            rows = connection.execute(
                "SELECT payload FROM tier_one.workspace_events WHERE tenant_id=? AND record_id=? ORDER BY version",
                (self._tenant_id, record_id),
            ).fetchall()
        return [json.loads(row[0]) for row in rows]
