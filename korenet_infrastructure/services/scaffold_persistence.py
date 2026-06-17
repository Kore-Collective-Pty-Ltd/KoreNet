"""PostgreSQL-backed persistence for tenant scaffold services (replaces in-memory stubs)."""

from __future__ import annotations

import json
import logging
import os
import uuid
from collections.abc import MutableMapping
from dataclasses import asdict, fields, is_dataclass
from datetime import datetime, timezone
from threading import RLock
from typing import Any, Dict, Generic, Iterable, Iterator, List, Optional, Type, TypeVar

logger = logging.getLogger("KoreNet.ScaffoldPersistence")

T = TypeVar("T")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS scaffold_service_records (
    service_name TEXT NOT NULL,
    item_id TEXT NOT NULL,
    payload JSONB NOT NULL,
    tenant_id TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (service_name, item_id)
);
CREATE INDEX IF NOT EXISTS idx_scaffold_service_name ON scaffold_service_records(service_name);
CREATE TABLE IF NOT EXISTS scaffold_service_audit (
    audit_id TEXT PRIMARY KEY,
    service_name TEXT NOT NULL,
    item_id TEXT NOT NULL,
    action TEXT NOT NULL,
    payload JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_scaffold_audit_service ON scaffold_service_audit(service_name);
"""

_global_mem: Dict[str, Dict[str, Dict[str, Any]]] = {}
_global_audit: Dict[str, List[Dict[str, Any]]] = {}
_schema_ready = False
_schema_lock = RLock()


def _is_production() -> bool:
    env = os.environ.get("ASPNETCORE_ENVIRONMENT", os.environ.get("ENVIRONMENT", "")).lower()
    if env in ("production", "prod"):
        return True
    return os.environ.get("KORENET_PRODUCTION", "").lower() in ("1", "true", "yes")


def _volatile_storage_allowed() -> bool:
    """In-memory scaffold storage is allowed only in explicit dev-volatile mode."""
    if os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip():
        return False
    if _is_production():
        return False
    return os.environ.get("KORENET_DEV_VOLATILE", "").lower() in ("1", "true", "yes")


class ScaffoldPersistenceRequired(RuntimeError):
    """Raised when scaffold persistence is required but PostgreSQL is unavailable."""


def _require_persistent_backend(db) -> None:
    if db.is_pg:
        return
    if _volatile_storage_allowed():
        return
    raise ScaffoldPersistenceRequired(
        "Scaffold persistence requires KORENET_PG_CONNECTION_STRING "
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
    """Low-level scaffold entity store (PostgreSQL with dev volatile fallback)."""

    def __init__(self, service_name: str, database: str = "") -> None:
        self.service_name = service_name
        self._database = database or os.environ.get("KORENET_DB_CRM", "korenet_crm")
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        global _schema_ready
        with _schema_lock:
            if _schema_ready:
                return
            try:
                from korenet_infrastructure.persistence.pg_database import (
                    DB_CRM,
                    KoreNetPGDatabase,
                )

                db = KoreNetPGDatabase(database=DB_CRM)
                if db.is_pg:
                    with db._connect() as conn:
                        cur = conn.cursor()
                        cur.execute(_SCHEMA)
                    logger.info("Scaffold persistence schema ready on %s", DB_CRM)
                _schema_ready = True
            except Exception as exc:
                if _is_production():
                    raise RuntimeError(
                        f"Scaffold persistence schema init failed in production: {exc}"
                    ) from exc
                logger.warning("Scaffold schema init deferred (dev volatile): %s", exc)
                _schema_ready = True

    def _db(self):
        from korenet_infrastructure.persistence.pg_database import DB_CRM, KoreNetPGDatabase

        return KoreNetPGDatabase(database=DB_CRM)

    def upsert(self, item_id: str, payload: Dict[str, Any], tenant_id: str = "") -> None:
        db = self._db()
        _require_persistent_backend(db)
        if db.is_pg:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO scaffold_service_records (service_name, item_id, payload, tenant_id)
                    VALUES (%s, %s, %s::jsonb, %s)
                    ON CONFLICT (service_name, item_id) DO UPDATE SET
                        payload = EXCLUDED.payload,
                        updated_at = NOW(),
                        tenant_id = EXCLUDED.tenant_id
                    """,
                    (self.service_name, item_id, json.dumps(payload), tenant_id),
                )
            return
        bucket = _global_mem.setdefault(self.service_name, {})
        bucket[item_id] = payload

    def get(self, item_id: str) -> Optional[Dict[str, Any]]:
        db = self._db()
        _require_persistent_backend(db)
        if db.is_pg:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    SELECT payload FROM scaffold_service_records
                    WHERE service_name = %s AND item_id = %s
                    """,
                    (self.service_name, item_id),
                )
                row = cur.fetchone()
                if not row:
                    return None
                payload = row[0]
                return payload if isinstance(payload, dict) else json.loads(payload)
        return _global_mem.get(self.service_name, {}).get(item_id)

    def list_all(self) -> List[Dict[str, Any]]:
        db = self._db()
        _require_persistent_backend(db)
        if db.is_pg:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    SELECT payload FROM scaffold_service_records
                    WHERE service_name = %s ORDER BY created_at DESC
                    """,
                    (self.service_name,),
                )
                rows = cur.fetchall()
                out: List[Dict[str, Any]] = []
                for row in rows:
                    payload = row[0]
                    out.append(payload if isinstance(payload, dict) else json.loads(payload))
                return out
        return list(_global_mem.get(self.service_name, {}).values())

    def delete(self, item_id: str) -> bool:
        db = self._db()
        _require_persistent_backend(db)
        if db.is_pg:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    DELETE FROM scaffold_service_records
                    WHERE service_name = %s AND item_id = %s
                    """,
                    (self.service_name, item_id),
                )
                return cur.rowcount > 0
        bucket = _global_mem.get(self.service_name, {})
        if item_id in bucket:
            del bucket[item_id]
            return True
        return False

    def append_audit(self, action: str, item_id: str, payload: Optional[Dict[str, Any]] = None) -> None:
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
        if db.is_pg:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    INSERT INTO scaffold_service_audit (audit_id, service_name, item_id, action, payload)
                    VALUES (%s, %s, %s, %s, %s::jsonb)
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
        _global_audit.setdefault(self.service_name, []).append(entry)

    def list_audit(self) -> List[Dict[str, Any]]:
        db = self._db()
        _require_persistent_backend(db)
        if db.is_pg:
            with db._connect() as conn:
                cur = conn.cursor()
                cur.execute(
                    """
                    SELECT audit_id, service_name, item_id, action, payload, created_at
                    FROM scaffold_service_audit
                    WHERE service_name = %s ORDER BY created_at DESC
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
                        "payload": r[4] if isinstance(r[4], dict) else json.loads(r[4] or "{}"),
                        "created_at": r[5].isoformat() if hasattr(r[5], "isoformat") else str(r[5]),
                    }
                    for r in rows
                    for action in [r[3]]
                ]
        return list(_global_audit.get(self.service_name, []))


class ScaffoldPersistedDict(MutableMapping, Generic[T]):
    """Dict-like store backed by PostgreSQL for scaffold item services."""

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
        self._hydrate()

    def _hydrate(self) -> None:
        for payload in self._store.list_all():
            item_id = payload.get(self._id_field)
            if not item_id:
                continue
            self._cache[item_id] = _record_from_dict(self._record_cls, payload)

    def __getitem__(self, key: str) -> T:
        with self._lock:
            if key not in self._cache:
                raise KeyError(key)
            return self._cache[key]

    def __setitem__(self, key: str, value: T) -> None:
        with self._lock:
            self._cache[key] = value
            self._store.upsert(key, _record_to_dict(value))

    def __delitem__(self, key: str) -> None:
        with self._lock:
            if key not in self._cache:
                raise KeyError(key)
            del self._cache[key]
            self._store.delete(key)

    def __iter__(self) -> Iterator[str]:
        return iter(self._cache)

    def __len__(self) -> int:
        return len(self._cache)

    def values(self) -> Iterable[T]:  # type: ignore[override]
        return self._cache.values()

    def get(self, key: str, default: Optional[T] = None) -> Optional[T]:
        with self._lock:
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
        self._hydrate()

    def _hydrate(self) -> None:
        for payload in self._store.list_all():
            self._records.append(_record_from_dict(self._record_cls, payload))

    def append(self, record: T) -> None:
        with self._lock:
            item_id = getattr(record, self._id_field)
            self._records.append(record)
            self._store.upsert(str(item_id), _record_to_dict(record))
            self._store.append_audit("CREATE", str(item_id))

    def remove(self, record: T) -> None:
        with self._lock:
            item_id = str(getattr(record, self._id_field))
            if record in self._records:
                self._records.remove(record)
            self._store.delete(item_id)
            self._store.append_audit("DELETE", item_id)

    def get_by_id(self, record_id: str) -> Optional[T]:
        return next((r for r in self._records if getattr(r, self._id_field) == record_id), None)

    def list_all(self) -> List[T]:
        return list(self._records)

    def persist_update(self, record: T) -> None:
        item_id = str(getattr(record, self._id_field))
        self._store.upsert(item_id, _record_to_dict(record))
        self._store.append_audit("UPDATE", item_id)

    def audit_log(self) -> List[Dict[str, Any]]:
        return self._store.list_audit()
