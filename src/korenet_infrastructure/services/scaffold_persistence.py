"""Azure SQL-backed persistence for tenant service records (file-backed dev fallback)."""

from __future__ import annotations

import json
import logging
import os
import uuid
from collections.abc import MutableMapping
from dataclasses import asdict, fields, is_dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from threading import RLock
from types import UnionType
from typing import (
    Any,
    Dict,
    Generic,
    Iterable,
    Iterator,
    List,
    Optional,
    Type,
    TypeVar,
    Union,
    get_args,
    get_origin,
    get_type_hints,
)

logger = logging.getLogger("KoreNet.ScaffoldPersistence")

T = TypeVar("T")

_SCHEMA = """
IF OBJECT_ID(N'scaffold_service_records', N'U') IS NULL
CREATE TABLE scaffold_service_records (
    service_name NVARCHAR(450) NOT NULL,
    item_id NVARCHAR(450) NOT NULL,
    payload NVARCHAR(MAX) NOT NULL,
    tenant_id NVARCHAR(450) NOT NULL CONSTRAINT df_scaffold_rec_tenant DEFAULT '',
    created_at DATETIME2 NOT NULL CONSTRAINT df_scaffold_rec_created DEFAULT SYSUTCDATETIME(),
    updated_at DATETIME2 NOT NULL CONSTRAINT df_scaffold_rec_updated DEFAULT SYSUTCDATETIME(),
    PRIMARY KEY (service_name, item_id)
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_scaffold_service_name' AND object_id = OBJECT_ID(N'scaffold_service_records'))
    CREATE INDEX idx_scaffold_service_name ON scaffold_service_records(service_name);
IF OBJECT_ID(N'scaffold_service_audit', N'U') IS NULL
CREATE TABLE scaffold_service_audit (
    audit_id NVARCHAR(450) PRIMARY KEY,
    service_name NVARCHAR(450) NOT NULL,
    item_id NVARCHAR(450) NOT NULL,
    action NVARCHAR(256) NOT NULL,
    payload NVARCHAR(MAX),
    created_at DATETIME2 NOT NULL CONSTRAINT df_scaffold_audit_created DEFAULT SYSUTCDATETIME()
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_scaffold_audit_service' AND object_id = OBJECT_ID(N'scaffold_service_audit'))
    CREATE INDEX idx_scaffold_audit_service ON scaffold_service_audit(service_name);
"""

_schema_ready = False
_schema_lock = RLock()

# Database-global application-lock resource used to serialize scaffold schema
# initialization (the CREATE TABLE / CREATE INDEX / ALTER TABLE DDL below)
# across every FastAPI pod and replica. The in-process ``_schema_lock`` only
# serializes threads within a single process; when multiple pods boot at once
# they each grab overlapping locks on the same objects and SQL Server can
# deadlock, wedging startup. Wrapping the DDL in a transaction-scoped
# ``sp_getapplock`` (``@LockOwner = 'Transaction'``) means exactly one pod runs
# the DDL at a time; the rest block briefly, then find every object already
# present (all statements are idempotent, so a no-op). The transaction-scoped
# owner is used rather than the session variant so the lock is released
# automatically when ``_connect``'s transaction commits or rolls back — no
# leak, no explicit unlock, no risk of a crashed pod holding it. The resource
# name is a fixed application-wide value chosen to be distinctive and unlikely
# to collide with any other applock namespace in the platform.
_SCHEMA_APPLOCK_RESOURCE = "korenet_scaffold_schema_5238410720260715"


def _is_production() -> bool:
    # Any production marker wins, including conflicting environment settings.
    return any(
        os.environ.get(name, "").strip().lower() in ("production", "prod")
        for name in ("ASPNETCORE_ENVIRONMENT", "ENVIRONMENT")
    ) or os.environ.get("KORENET_PRODUCTION", "").strip().lower() in ("1", "true", "yes")


def _volatile_storage_allowed() -> bool:
    """File-backed dev storage when no SQL connstring is set (never in prod)."""
    try:
        from korenet_infrastructure.persistence.sync_ledger_schema import (
            resolve_sql_connection_string,
        )

        if resolve_sql_connection_string():
            return False
    except Exception:  # noqa: BLE001 - treat resolver failure as unconfigured
        pass
    if _is_production():
        return False
    return os.environ.get("KORENET_DEV_VOLATILE", "").lower() in ("1", "true", "yes")


def _file_root() -> Path:
    root = Path(os.environ.get("KORENET_SCAFFOLD_DATA_DIR", "data/scaffold"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def _file_service_dir(service_name: str) -> Path:
    path = _file_root() / service_name
    path.mkdir(parents=True, exist_ok=True)
    return path


def _file_record_path(service_name: str, item_id: str) -> Path:
    safe_id = item_id.replace("/", "_")
    return _file_service_dir(service_name) / f"{safe_id}.json"


def _file_audit_path(service_name: str) -> Path:
    return _file_service_dir(service_name) / "audit.jsonl"


class ScaffoldPersistenceRequired(RuntimeError):
    """Raised when scaffold persistence is required but Azure SQL is unavailable."""


def _require_persistent_backend(db) -> None:
    if db.is_sql:
        return
    if _volatile_storage_allowed():
        return
    raise ScaffoldPersistenceRequired(
        "Scaffold persistence requires KORENET_SQL_CONNECTION_STRING "
        "(or KORENET_DEV_VOLATILE=1 in non-production dev only)."
    )


def _record_to_dict(record: Any) -> Dict[str, Any]:
    if hasattr(record, "to_dict") and callable(record.to_dict):
        return record.to_dict()
    if is_dataclass(record):
        return asdict(record)
    if isinstance(record, dict):
        return record
    raise TypeError(f"Unsupported scaffold record type: {type(record)!r}")


def _record_from_dict(record_cls: Type[T], payload: Dict[str, Any]) -> T:
    from_dict = getattr(record_cls, "from_dict", None)
    if callable(from_dict):
        return from_dict(payload)  # type: ignore[misc,no-any-return]
    if is_dataclass(record_cls):
        allowed = {f.name for f in fields(record_cls)}
        return record_cls(**{k: v for k, v in payload.items() if k in allowed})
    return record_cls(**payload)  # type: ignore[misc]


class ScaffoldStore:
    """Low-level service entity store (Azure SQL; file-backed in dev-volatile mode)."""

    def _file_upsert(self, item_id: str, payload: Dict[str, Any]) -> None:
        path = _file_record_path(self.service_name, item_id)
        path.write_text(json.dumps(payload, default=str), encoding="utf-8")

    def _file_get(self, item_id: str) -> Optional[Dict[str, Any]]:
        path = _file_record_path(self.service_name, item_id)
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def _file_list_all(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for path in sorted(_file_service_dir(self.service_name).glob("*.json")):
            if path.name == "audit.jsonl":
                continue
            try:
                out.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        return out

    def _file_delete(self, item_id: str) -> bool:
        path = _file_record_path(self.service_name, item_id)
        if path.is_file():
            path.unlink()
            return True
        return False

    def _file_append_audit(self, entry: Dict[str, Any]) -> None:
        audit_path = _file_audit_path(self.service_name)
        with audit_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, default=str) + "\n")

    def _file_list_audit(self) -> List[Dict[str, Any]]:
        audit_path = _file_audit_path(self.service_name)
        if not audit_path.is_file():
            return []
        rows: List[Dict[str, Any]] = []
        for line in audit_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        return rows

    def __init__(self, service_name: str, database: str = "") -> None:
        self.service_name = service_name
        self._database = database or os.environ.get("KORENET_DB_CRM", "KoreNetProd")
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        global _schema_ready
        with _schema_lock:
            if _schema_ready:
                return
            import time as _time

            last_exc: Optional[Exception] = None
            for attempt in range(3):
                try:
                    from korenet_infrastructure.persistence.sql_database import (
                        DB_CRM,
                        KoreNetSqlDatabase,
                    )

                    db = KoreNetSqlDatabase(database=DB_CRM)
                    if db.is_sql:
                        with db._connect() as conn:
                            cur = conn.cursor()
                            # Serialize schema DDL across all pods/replicas via
                            # a transaction-scoped application lock. Only one
                            # pod runs the CREATE/ALTER DDL at a time; the rest
                            # block here, then proceed once it commits (all
                            # statements are idempotent → no-op). This removes
                            # the concurrent-DDL deadlock that wedged startup.
                            # The lock auto-releases when this transaction
                            # commits/rolls back (see KoreNetSqlDatabase._connect).
                            cur.execute(
                                """
                                DECLARE @lock_result INT;
                                EXEC @lock_result = sp_getapplock
                                    @Resource = ?,
                                    @LockMode = 'Exclusive',
                                    @LockOwner = 'Transaction',
                                    @LockTimeout = 60000;
                                IF @lock_result < 0
                                    THROW 51000, 'scaffold schema applock not acquired', 1;
                                """,
                                (_SCHEMA_APPLOCK_RESOURCE,),
                            )
                            cur.execute(_SCHEMA)
                            # Self-heal: tables created before tenant_id was added
                            # to _SCHEMA are migrated additively and idempotently.
                            # The COL_LENGTH guard is a no-op when the column is
                            # already present, and also makes startup resilient
                            # to the concurrent-DDL race that can briefly surface
                            # "column ... does not exist" when multiple pods run
                            # CREATE TABLE simultaneously on first boot.
                            cur.execute(
                                "IF COL_LENGTH('scaffold_service_records', 'tenant_id') IS NULL "
                                "ALTER TABLE scaffold_service_records "
                                "ADD tenant_id NVARCHAR(450) NOT NULL "
                                "CONSTRAINT df_scaffold_rec_tenant_heal DEFAULT ''"
                            )
                        logger.info("Scaffold persistence schema ready on %s", DB_CRM)
                    _schema_ready = True
                    return
                except (
                    Exception
                ) as exc:  # noqa: BLE001 - retried below; fail-closed after
                    last_exc = exc
                    logger.warning(
                        "Scaffold schema init attempt %d/3 failed: %s", attempt + 1, exc
                    )
                    _time.sleep(0.5 * (attempt + 1))

            # All retries exhausted: a persistent (not transient) failure.
            # Fail-closed in production — the scaffold store is a durable backend
            # and silently degrading it would mask real persistence loss. The
            # CRM/tenant_id schema-drift that historically surfaced here is now
            # self-healed inside _CRM_SCHEMA (idempotent ADD COLUMN before index
            # creation), so a remaining failure here is genuinely actionable.
            if _is_production():
                raise RuntimeError(
                    f"Scaffold persistence schema init failed in production "
                    f"after retries: {last_exc}"
                ) from last_exc
            logger.warning("Scaffold schema init deferred (dev volatile): %s", last_exc)
            _schema_ready = True

    def _db(self):
        from korenet_infrastructure.persistence.sql_database import (
            DB_CRM,
            KoreNetSqlDatabase,
        )

        return KoreNetSqlDatabase(database=DB_CRM)

    def _mirror_redis(self):
        from korenet_infrastructure.services.scaffold_redis_cache import (
            ScaffoldRedisMirror,
        )

        return ScaffoldRedisMirror.shared()

    def _mirror_redis_upsert(self, item_id: str, payload: Dict[str, Any]) -> None:
        try:
            self._mirror_redis().set_record(self.service_name, item_id, payload)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Scaffold Redis mirror upsert skipped: %s", exc)

    def _mirror_redis_get(self, item_id: str) -> Optional[Dict[str, Any]]:
        try:
            return self._mirror_redis().get_record(self.service_name, item_id)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Scaffold Redis mirror get skipped: %s", exc)
            return None

    def _mirror_redis_delete(self, item_id: str) -> None:
        try:
            self._mirror_redis().delete_record(self.service_name, item_id)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Scaffold Redis mirror delete skipped: %s", exc)

    def _mirror_redis_list_all(self) -> List[Dict[str, Any]]:
        try:
            return self._mirror_redis().list_records(self.service_name)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Scaffold Redis mirror list skipped: %s", exc)
            return []

    def upsert(
        self, item_id: str, payload: Dict[str, Any], tenant_id: str = ""
    ) -> None:
        db = self._db()
        _require_persistent_backend(db)
        if db.is_sql:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    MERGE scaffold_service_records WITH (HOLDLOCK) AS target
                    USING (
                        SELECT ? AS service_name, ? AS item_id,
                               ? AS payload, ? AS tenant_id
                    ) AS source
                    ON target.service_name = source.service_name
                       AND target.item_id = source.item_id
                    WHEN MATCHED THEN UPDATE SET
                        payload = source.payload,
                        updated_at = SYSUTCDATETIME(),
                        tenant_id = source.tenant_id
                    WHEN NOT MATCHED THEN INSERT
                        (service_name, item_id, payload, tenant_id)
                        VALUES (source.service_name, source.item_id,
                                source.payload, source.tenant_id);
                    """,
                    (self.service_name, item_id, json.dumps(payload), tenant_id),
                )
        else:
            self._file_upsert(item_id, payload)
        self._mirror_redis_upsert(item_id, payload)

    def get(self, item_id: str) -> Optional[Dict[str, Any]]:
        mirrored = self._mirror_redis_get(item_id)
        if mirrored is not None:
            return mirrored

        db = self._db()
        _require_persistent_backend(db)
        if db.is_sql:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    SELECT payload FROM scaffold_service_records
                    WHERE service_name = ? AND item_id = ?
                    """,
                    (self.service_name, item_id),
                )
                row = cur.fetchone()
                if not row:
                    return None
                payload = row[0]
                resolved = payload if isinstance(payload, dict) else json.loads(payload)
        else:
            resolved = self._file_get(item_id)

        if resolved is not None:
            self._mirror_redis_upsert(item_id, resolved)
        return resolved

    def list_all(self) -> List[Dict[str, Any]]:
        db = self._db()
        _require_persistent_backend(db)
        if db.is_sql:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    SELECT item_id, payload FROM scaffold_service_records
                    WHERE service_name = ? ORDER BY created_at DESC
                    """,
                    (self.service_name,),
                )
                rows = cur.fetchall()
                out: List[Dict[str, Any]] = []
                for row in rows:
                    item_id = row[0]
                    payload = row[1]
                    resolved = (
                        payload if isinstance(payload, dict) else json.loads(payload)
                    )
                    out.append(resolved)
                    self._mirror_redis_upsert(str(item_id), resolved)
        else:
            out = self._file_list_all()
            for path in sorted(_file_service_dir(self.service_name).glob("*.json")):
                if path.name == "audit.jsonl":
                    continue
                item_id = path.stem
                payload = self._file_get(item_id)
                if payload is not None:
                    self._mirror_redis_upsert(item_id, payload)

        return out

    def delete(self, item_id: str) -> bool:
        db = self._db()
        _require_persistent_backend(db)
        if db.is_sql:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    DELETE FROM scaffold_service_records
                    WHERE service_name = ? AND item_id = ?
                    """,
                    (self.service_name, item_id),
                )
                deleted = cur.rowcount > 0
        else:
            deleted = self._file_delete(item_id)
        self._mirror_redis_delete(item_id)
        return deleted

    def append_audit(
        self, action: str, item_id: str, payload: Optional[Dict[str, Any]] = None
    ) -> None:
        entry = {
            "audit_id": str(uuid.uuid4()),
            "service_name": self.service_name,
            "item_id": item_id,
            "action": action,
            "payload": payload or {},
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        db = self._db()
        _require_persistent_backend(db)
        if db.is_sql:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO scaffold_service_audit (audit_id, service_name, item_id, action, payload)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        entry["audit_id"],
                        self.service_name,
                        item_id,
                        action,
                        json.dumps(entry["payload"]),
                    ),
                )
            return
        self._file_append_audit(entry)

    def list_audit(self) -> List[Dict[str, Any]]:
        db = self._db()
        _require_persistent_backend(db)
        if db.is_sql:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    SELECT audit_id, service_name, item_id, action, payload, created_at
                    FROM scaffold_service_audit
                    WHERE service_name = ? ORDER BY created_at DESC
                    """,
                    (self.service_name,),
                )
                rows = cur.fetchall()
                return [
                    {
                        "audit_id": r[0],
                        "service_name": r[1],
                        "item_id": r[2],
                        "action": action,
                        "payload": (
                            r[4] if isinstance(r[4], dict) else json.loads(r[4] or "{}")
                        ),
                        "created_at": (
                            r[5].isoformat()
                            if hasattr(r[5], "isoformat")
                            else str(r[5])
                        ),
                    }
                    for r in rows
                    for action in [r[3]]
                ]
        return self._file_list_audit()


class ScaffoldPersistedDict(MutableMapping, Generic[T]):
    """Dict-like store backed by Azure SQL for scaffold item services."""

    def __init__(
        self,
        service_name: str,
        record_cls: Type[T],
        id_field: str = "item_id",
    ) -> None:
        self._store = ScaffoldStore(service_name)
        self._record_cls = record_cls
        self._id_field = id_field
        self._lock = RLock()
        self._cache: Dict[str, T] = {}
        self._hydrated = False

    def _hydrate(self) -> None:
        for payload in self._store.list_all():
            item_id = payload.get(self._id_field)
            if not item_id:
                continue
            self._cache[item_id] = _record_from_dict(self._record_cls, payload)
        self._hydrated = True

    def _ensure_hydrated(self) -> None:
        if self._hydrated:
            return
        with self._lock:
            if not self._hydrated:
                self._hydrate()

    def __getitem__(self, key: str) -> T:
        with self._lock:
            self._ensure_hydrated()
            if key not in self._cache:
                raise KeyError(key)
            return self._cache[key]

    def __setitem__(self, key: str, value: T) -> None:
        with self._lock:
            self._ensure_hydrated()
            self._cache[key] = value
            self._store.upsert(key, _record_to_dict(value))

    def __delitem__(self, key: str) -> None:
        with self._lock:
            self._ensure_hydrated()
            if key not in self._cache:
                raise KeyError(key)
            del self._cache[key]
            self._store.delete(key)

    def __iter__(self) -> Iterator[str]:
        self._ensure_hydrated()
        return iter(self._cache)

    def __len__(self) -> int:
        self._ensure_hydrated()
        return len(self._cache)

    def values(self) -> Iterable[T]:  # type: ignore[override]
        self._ensure_hydrated()
        return self._cache.values()

    def get(self, key: str, default: Optional[T] = None) -> Optional[T]:
        with self._lock:
            self._ensure_hydrated()
            return self._cache.get(key, default)


class ScaffoldPersistedRecords(Generic[T]):
    """List-like store backed by PostgreSQL for portal scaffold services."""

    def __init__(
        self,
        service_name: str,
        record_cls: Type[T],
        id_field: str = "record_id",
    ) -> None:
        self._store = ScaffoldStore(service_name)
        self._record_cls = record_cls
        self._id_field = id_field
        self._lock = RLock()
        self._records: List[T] = []
        self._hydrated = False

    def _hydrate(self) -> None:
        for payload in self._store.list_all():
            self._records.append(_record_from_dict(self._record_cls, payload))
        self._hydrated = True

    def _ensure_hydrated(self) -> None:
        if self._hydrated:
            return
        with self._lock:
            if not self._hydrated:
                self._hydrate()

    def append(self, record: T) -> None:
        with self._lock:
            self._ensure_hydrated()
            item_id = str(getattr(record, self._id_field))
            existing = self.get_by_id(item_id)
            if existing is None:
                self._records.append(record)
            else:
                self._records[self._records.index(existing)] = record
            self._store.upsert(item_id, _record_to_dict(record))
            self._store.append_audit(
                "CREATE" if existing is None else "UPDATE", item_id
            )

    def remove(self, record: T) -> None:
        with self._lock:
            self._ensure_hydrated()
            item_id = str(getattr(record, self._id_field))
            if record in self._records:
                self._records.remove(record)
            self._store.delete(item_id)
            self._store.append_audit("DELETE", item_id)

    def get_by_id(self, record_id: str) -> Optional[T]:
        self._ensure_hydrated()
        return next((r for r in self._records if getattr(r, self._id_field) == record_id), None)

    def list_all(self) -> List[T]:
        self._ensure_hydrated()
        return list(self._records)

    def __len__(self) -> int:
        with self._lock:
            self._ensure_hydrated()
            return len(self._records)

    def persist_update(self, record: T) -> None:
        item_id = str(getattr(record, self._id_field))
        self._store.upsert(item_id, _record_to_dict(record))
        self._store.append_audit("UPDATE", item_id)

    def audit_log(self) -> List[Dict[str, Any]]:
        return self._store.list_audit()


# ── Split-brain hardening: full-fidelity record codec ─────────────────────
#
# ``to_dict()`` on several scaffold records is intentionally lossy (it is a
# dashboard projection — e.g. ``ApprovalRequest.to_dict`` drops the step list,
# ``APIKey.to_dict`` drops ``key_hash``). Persisting those projections would
# corrupt state on rehydration, so cross-pod sync uses a deep codec instead:
# dataclasses → dicts, Enums → their values, containers recursed. Decoding is
# driven by the record's own type hints so Enum fields, Optional[...] and
# nested dataclass collections round-trip back to real objects.


def scaffold_encode(value: Any) -> Any:
    """Deep JSON-safe encoding of a scaffold record/value."""
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: scaffold_encode(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {_encode_key(k): scaffold_encode(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [scaffold_encode(v) for v in value]
    return value


def _encode_key(key: Any) -> Any:
    return key.value if isinstance(key, Enum) else key


_HINTS_CACHE: Dict[type, Dict[str, Any]] = {}


def _hints_for(cls: type) -> Dict[str, Any]:
    hints = _HINTS_CACHE.get(cls)
    if hints is None:
        try:
            hints = get_type_hints(cls)
        except Exception:  # noqa: BLE001 - fall back to raw (possibly str) types
            hints = {f.name: f.type for f in fields(cls)}
        _HINTS_CACHE[cls] = hints
    return hints


def scaffold_decode(tp: Any, value: Any) -> Any:
    """Rehydrate a JSON value into the annotated type hint."""
    if tp is None or isinstance(tp, str):
        return value
    origin = get_origin(tp)
    if origin is Union or origin is UnionType:
        if value is None:
            return None
        args = [a for a in get_args(tp) if a is not type(None)]
        return scaffold_decode(args[0] if args else None, value)
    if origin in (list, tuple, set, frozenset):
        args = get_args(tp)
        item_tp = args[0] if args else None
        decoded = [scaffold_decode(item_tp, v) for v in value]
        if origin is tuple:
            return tuple(decoded)
        if origin in (set, frozenset):
            return origin(decoded)
        return decoded
    if origin is dict:
        args = get_args(tp)
        key_tp = args[0] if len(args) == 2 else None
        val_tp = args[1] if len(args) == 2 else None
        return {
            _decode_key(key_tp, k): scaffold_decode(val_tp, v)
            for k, v in value.items()
        }
    if isinstance(tp, type):
        if issubclass(tp, Enum):
            return tp(value)
        if is_dataclass(tp) and isinstance(value, dict):
            return scaffold_decode_record(tp, value)
    return value


def _decode_key(tp: Any, key: Any) -> Any:
    if isinstance(tp, type) and issubclass(tp, Enum):
        return tp(key)
    if tp is int and isinstance(key, str) and key.isdigit():
        return int(key)
    return key


def scaffold_decode_record(record_cls: Type[T], payload: Dict[str, Any]) -> T:
    """Rehydrate a dataclass record from a scaffold_encode'd payload."""
    hints = _hints_for(record_cls)
    kwargs = {}
    for f in fields(record_cls):
        if f.name in payload:
            kwargs[f.name] = scaffold_decode(hints.get(f.name), payload[f.name])
    return record_cls(**kwargs)


class ScaffoldSharedDict(MutableMapping, Generic[T]):
    """Non-caching dict facade over the shared :class:`ScaffoldStore`.

    Replica-safe replacement for ``self._store: Dict[str, Rec] = {}`` in the
    generated scaffold services. Unlike :class:`ScaffoldPersistedDict` it keeps
    **no** hydrated cache: every read resolves through ``ScaffoldStore.get()``
    (or ``list_all()`` for whole-collection access) so state written by other
    pods is visible immediately — the cross-pod consistency the cached variant
    cannot provide. Writes are write-through: the local dict is updated first
    (preserving in-process object identity) and the shared store is upserted
    best-effort, matching the pattern established by ``payment_deduplication``.

    When no shared backend is configured (dev/test without
    ``KORENET_SQL_CONNECTION_STRING`` / ``KORENET_DEV_VOLATILE``) the facade
    degrades to a plain in-process dict — identical to the previous behaviour.
    """

    def __init__(
        self,
        service_name: str,
        record_cls: Type[T],
        id_field: Optional[str] = None,
    ) -> None:
        self._service_name = service_name
        self._record_cls = record_cls
        self._id_field = id_field or fields(record_cls)[0].name
        self._local: Dict[str, T] = {}
        self._backend_store: Any = None
        self._backend_broken = False

    def _backend(self) -> Optional[ScaffoldStore]:
        """Lazily resolve the shared store; never touches infra at import."""
        if self._backend_store is None and not self._backend_broken:
            try:
                self._backend_store = ScaffoldStore(self._service_name)
            except Exception:  # noqa: BLE001 - fall back to in-process dict
                self._backend_broken = True
        return self._backend_store

    def _record_id(self, record: T) -> str:
        return str(getattr(record, self._id_field, ""))

    def _get_shared(self, key: str) -> Optional[T]:
        store = self._backend()
        if store is None:
            return None
        try:
            payload = store.get(key)
        except Exception:  # noqa: BLE001 - degrade to local state
            return None
        if payload is None:
            return None
        try:
            return scaffold_decode_record(self._record_cls, payload)
        except Exception:  # noqa: BLE001 - unreadable payload → local
            return None

    def _merged(self) -> Dict[str, T]:
        """Shared records (authoritative) plus local-only fallback writes."""
        merged: Dict[str, T] = {}
        store = self._backend()
        if store is not None:
            try:
                for payload in store.list_all():
                    rec = scaffold_decode_record(self._record_cls, payload)
                    merged[self._record_id(rec)] = rec
            except Exception:  # noqa: BLE001 - degrade to local view
                merged = {}
        for key, value in self._local.items():
            merged.setdefault(key, value)
        return merged

    def __getitem__(self, key: str) -> T:
        rec = self._get_shared(key)
        if rec is not None:
            return rec
        if key in self._local:
            return self._local[key]
        raise KeyError(key)

    def __setitem__(self, key: str, value: T) -> None:
        self._local[key] = value
        store = self._backend()
        if store is not None:
            try:
                store.upsert(key, scaffold_encode(value))
            except Exception:  # noqa: BLE001 - local write already landed
                pass

    def __delitem__(self, key: str) -> None:
        had_local = key in self._local
        self._local.pop(key, None)
        removed_remote = False
        store = self._backend()
        if store is not None:
            try:
                removed_remote = bool(store.delete(key))
            except Exception:  # noqa: BLE001 - best-effort eviction
                pass
        if not had_local and not removed_remote:
            raise KeyError(key)

    def __iter__(self) -> Iterator[str]:
        return iter(self._merged())

    def __len__(self) -> int:
        return len(self._merged())
