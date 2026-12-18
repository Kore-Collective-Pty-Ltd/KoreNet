"""K-ALEF store — one method surface, two backends.

``MemoryStore`` powers dev/tests. ``MssqlStore`` persists to the kalef.*
document tables from db/azure-sql/130_kalef.sql: each entity class maps to
one table (id PK + JSON payload), with an append-only kalef.history audit
trail and a kalef.consumed_actions replay-protection ledger.

All write paths append history — nothing here deletes or mutates audit
rows. Idempotency: callers may pass an idempotencyKey; the store dedupes on
(entity, key) so a retried write is a no-op, never a duplicate.
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import db as dbmod


class StoreError(Exception):
    """Backend-neutral store failure."""


class NotFoundError(StoreError):
    pass


class DuplicateError(StoreError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


def _j(v: Any) -> str:
    return json.dumps(v, sort_keys=True, default=str)


# Entity tables: name -> id prefix.
ENTITIES = {
    "agent": "agt",
    "feedback": "fb",
    "outcome": "oc",
    "knowledge": "kn",
    "memory": "mem",
    "improvement": "imp",
    "model": "mdl",
    "experiment": "exp",
    "approval": "apr",
    "release": "rel",
    "prediction": "prd",
}


class MemoryStore:
    """In-memory backend — dev/test only."""

    backend = "memory"

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._docs: Dict[str, Dict[str, Dict[str, Any]]] = {
            k: {} for k in ENTITIES
        }
        self._history: List[Dict[str, Any]] = []
        self._consumed: Dict[str, str] = {}  # idempotency/action key -> entity id
        self._idem: Dict[Tuple[str, str], str] = {}

    # ------------------------------------------------------------- helpers

    def _table(self, entity: str) -> Dict[str, Dict[str, Any]]:
        if entity not in ENTITIES:
            raise StoreError(f"unknown entity {entity}")
        return self._docs[entity]

    def audit(
        self,
        entity: str,
        entity_id: str,
        action: str,
        actor: str,
        detail: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        rec = {
            "seq": len(self._history) + 1,
            "entity": entity,
            "entityId": entity_id,
            "action": action,
            "actor": actor,
            "detail": detail or {},
            "correlationId": correlation_id,
            "atUtc": _now(),
        }
        self._history.append(rec)
        return rec

    def put(
        self,
        entity: str,
        doc: Dict[str, Any],
        actor: str,
        id_key: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        correlation_id: Optional[str] = None,
        doc_id: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], bool]:
        """Insert-or-idempotent-return. Returns (doc, created)."""
        with self._lock:
            if idempotency_key:
                existing = self._idem.get((entity, idempotency_key))
                if existing is not None:
                    return self._table(entity)[existing], False
            key = doc_id or _new_id(ENTITIES[entity])
            if key in self._table(entity):
                raise DuplicateError(f"{entity} {key} already exists")
            doc = dict(doc)
            doc["id"] = key
            doc.setdefault("createdAtUtc", _now())
            doc["updatedAtUtc"] = doc["createdAtUtc"]
            self._table(entity)[key] = doc
            if id_key:
                self._consumed[id_key] = key
            if idempotency_key:
                self._idem[(entity, idempotency_key)] = key
            self.audit(entity, key, "created", actor, correlation_id=correlation_id)
            return doc, True

    def get(self, entity: str, doc_id: str) -> Dict[str, Any]:
        doc = self._table(entity).get(doc_id)
        if doc is None:
            raise NotFoundError(f"{entity} {doc_id} not found")
        return doc

    def find(self, entity: str, **filters: Any) -> List[Dict[str, Any]]:
        out = []
        for doc in self._table(entity).values():
            if all(doc.get(k) == v for k, v in filters.items() if v is not None):
                out.append(doc)
        return out

    def find_one(self, entity: str, **filters: Any) -> Optional[Dict[str, Any]]:
        rows = self.find(entity, **filters)
        return rows[0] if rows else None

    def update(
        self,
        entity: str,
        doc_id: str,
        patch: Dict[str, Any],
        actor: str,
        action: str = "updated",
        correlation_id: Optional[str] = None,
        detail: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            doc = self.get(entity, doc_id)
            doc.update(patch)
            doc["updatedAtUtc"] = _now()
            self.audit(entity, doc_id, action, actor,
                      detail=detail or patch, correlation_id=correlation_id)
            return doc

    def list_history(
        self, entity: Optional[str] = None, entity_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        return [
            h for h in self._history
            if (entity is None or h["entity"] == entity)
            and (entity_id is None or h["entityId"] == entity_id)
        ]

    def consume_action(self, key: str) -> bool:
        """Replay protection: True the first time a key is consumed."""
        with self._lock:
            if key in self._consumed:
                return False
            self._consumed[key] = "consumed"
            return True

    def is_consumed(self, key: str) -> bool:
        return key in self._consumed


class MssqlStore(MemoryStore):
    """MSSQL backend — kalef.* document tables, same method surface.

    Payload columns hold the entity JSON; queryable columns are projected
    for the filters the control plane actually uses. The history table is
    append-only by convention and by permission (no UPDATE/DELETE grants).
    """

    backend = "mssql"

    def __init__(self) -> None:
        # Do NOT call super().__init__ for state we won't use; keep _history
        # for the in-process audit mirror used by tests of the API layer.
        self._lock = threading.Lock()
        self._docs = {k: {} for k in ENTITIES}
        self._history = []
        self._consumed = {}
        self._idem = {}
        self._conn = dbmod.get_connection()
        if self._conn is None:
            raise StoreError("MssqlStore requested with no MSSQL connection")

    def _q(self, sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
        try:
            cur = self._conn.cursor()
            cur.execute(sql, params)
            cols = [c[0] for c in (cur.description or [])]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
        except Exception:
            dbmod.reset_connection()
            self._conn = dbmod.get_connection()
            cur = self._conn.cursor()
            cur.execute(sql, params)
            cols = [c[0] for c in (cur.description or [])]
            return [dict(zip(cols, r)) for r in cur.fetchall()]

    def _x(self, sql: str, params: tuple = ()) -> None:
        try:
            self._conn.execute(sql, params)
        except Exception:
            dbmod.reset_connection()
            self._conn = dbmod.get_connection()
            self._conn.execute(sql, params)

    def put(
        self,
        entity: str,
        doc: Dict[str, Any],
        actor: str,
        id_key: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        correlation_id: Optional[str] = None,
        doc_id: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], bool]:
        if idempotency_key:
            row = self._q(
                "SELECT entityId FROM kalef.idempotency WHERE entity=? AND idemKey=?",
                (entity, idempotency_key),
            )
            if row:
                return self.get(entity, row[0]["entityId"]), False
        key = doc_id or _new_id(ENTITIES[entity])
        doc = dict(doc)
        doc["id"] = key
        doc.setdefault("createdAtUtc", _now())
        doc["updatedAtUtc"] = doc["createdAtUtc"]
        try:
            self._x(
                "INSERT INTO kalef.docs(entity, id, doc) VALUES (?,?,?)",
                (entity, key, _j(doc)),
            )
        except Exception as exc:
            raise DuplicateError(f"{entity} {key}: {exc}")
        if idempotency_key:
            self._x(
                "INSERT INTO kalef.idempotency(entity, idemKey, entityId) VALUES (?,?,?)",
                (entity, idempotency_key, key),
            )
        if id_key:
            self._x(
                "INSERT INTO kalef.consumed_actions(actionKey, entityId) VALUES (?,?)",
                (id_key, key),
            )
        self.audit(entity, key, "created", actor, correlation_id=correlation_id)
        return doc, True

    def get(self, entity: str, doc_id: str) -> Dict[str, Any]:
        rows = self._q(
            "SELECT doc FROM kalef.docs WHERE entity=? AND id=?", (entity, doc_id)
        )
        if not rows:
            raise NotFoundError(f"{entity} {doc_id} not found")
        return json.loads(rows[0]["doc"])

    def find(self, entity: str, **filters: Any) -> List[Dict[str, Any]]:
        rows = self._q("SELECT doc FROM kalef.docs WHERE entity=?", (entity,))
        out = []
        for r in rows:
            doc = json.loads(r["doc"])
            if all(doc.get(k) == v for k, v in filters.items() if v is not None):
                out.append(doc)
        return out

    def update(
        self,
        entity: str,
        doc_id: str,
        patch: Dict[str, Any],
        actor: str,
        action: str = "updated",
        correlation_id: Optional[str] = None,
        detail: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        doc = self.get(entity, doc_id)
        doc.update(patch)
        doc["updatedAtUtc"] = _now()
        self._x(
            "UPDATE kalef.docs SET doc=? WHERE entity=? AND id=?",
            (_j(doc), entity, doc_id),
        )
        self.audit(entity, doc_id, action, actor,
                   detail=detail or patch, correlation_id=correlation_id)
        return doc

    def audit(
        self,
        entity: str,
        entity_id: str,
        action: str,
        actor: str,
        detail: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        rec = {
            "entity": entity,
            "entityId": entity_id,
            "action": action,
            "actor": actor,
            "detail": detail or {},
            "correlationId": correlation_id,
            "atUtc": _now(),
        }
        self._x(
            "INSERT INTO kalef.history(entity, entityId, action, actor, detail, correlationId, atUtc)"
            " VALUES (?,?,?,?,?,?,?)",
            (entity, entity_id, action, actor, _j(rec["detail"]),
             correlation_id, rec["atUtc"]),
        )
        self._history.append(dict(rec, seq=len(self._history) + 1))
        return rec

    def list_history(
        self, entity: Optional[str] = None, entity_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        sql = ("SELECT entity, entityId, action, actor, detail, correlationId, atUtc"
               " FROM kalef.history WHERE 1=1")
        params: list = []
        if entity:
            sql += " AND entity=?"
            params.append(entity)
        if entity_id:
            sql += " AND entityId=?"
            params.append(entity_id)
        sql += " ORDER BY seq"
        rows = self._q(sql, tuple(params))
        for r in rows:
            r["detail"] = json.loads(r["detail"]) if r.get("detail") else {}
        return rows

    def consume_action(self, key: str) -> bool:
        try:
            self._x(
                "INSERT INTO kalef.consumed_actions(actionKey, entityId) VALUES (?,?)",
                (key, "consumed"),
            )
            return True
        except Exception:
            return False

    def is_consumed(self, key: str) -> bool:
        return bool(
            self._q(
                "SELECT 1 AS x FROM kalef.consumed_actions WHERE actionKey=?",
                (key,),
            )
        )


_store: Optional[MemoryStore] = None
_store_lock = threading.Lock()


def get_store() -> MemoryStore:
    """MSSQL when configured, else in-memory (dev/test). KALEF_REQUIRE_MSSQL
    enforces the durable path in production."""
    global _store
    if _store is not None:
        return _store
    with _store_lock:
        if _store is not None:
            return _store
        conn = dbmod.get_connection()
        if conn is not None:
            _store = MssqlStore()
        else:
            dbmod.require_satisfied()
            _store = MemoryStore()
        return _store


def reset_store() -> None:
    """Test hook."""
    global _store
    with _store_lock:
        _store = None
