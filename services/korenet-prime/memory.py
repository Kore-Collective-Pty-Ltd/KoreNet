"""Unified Agent Memory Fabric (foundation capability #2) — full backends.

Scopes:
  * ``session`` — ephemeral, TTL-oriented. Prefers Redis (native TTL); falls back
    to the in-memory backend when Redis is not configured.
  * ``agent``   — per-agent durable. Prefers SQL Server; in-memory fallback.
  * ``org``     — shared durable. Prefers SQL Server; in-memory fallback.

Recall is semantic when Azure OpenAI embeddings are configured (cosine ranking
over stored vectors) and lexical (substring) otherwise. Every write stores an
embedding when the embeddings client is available, so semantic recall works
across all three backends.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import embeddings

import db
from runtime import durable_required, report_failure

VALID_SCOPES = ("session", "agent", "org")


def _now() -> float:
    return time.time()


def _dt(expires_epoch: Optional[float]):
    if expires_epoch is None:
        return None
    return datetime.fromtimestamp(expires_epoch, tz=timezone.utc)


class _Unavailable:
    """Fail-closed backend for required durable scopes lacking SQL authority."""

    def put(self, *args, **kwargs):
        raise RuntimeError("durable memory backend is unavailable")

    def get(self, *args, **kwargs):
        raise RuntimeError("Durable memory backend is unavailable")

    def scan(self, *args, **kwargs):
        raise RuntimeError("Durable memory backend is unavailable")


class _InMemoryBackend:
    """Thread-safe in-memory KV with TTL and stored embeddings."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._data: Dict[str, Dict[str, Dict[str, Any]]] = {s: {} for s in VALID_SCOPES}

    def put(
        self,
        scope: str,
        key: str,
        value: Any,
        meta: Dict[str, Any],
        ttl: Optional[int],
        embedding: Optional[List[float]],
    ) -> None:
        expires = _now() + ttl if ttl else None
        with self._lock:
            self._data[scope][key] = {
                "value": value,
                "meta": meta,
                "expiresAt": expires,
                "embedding": embedding,
            }

    def get(self, scope: str, key: str) -> Optional[Any]:
        with self._lock:
            rec = self._data[scope].get(key)
            if rec is None:
                return None
            if rec["expiresAt"] is not None and _now() > rec["expiresAt"]:
                del self._data[scope][key]
                return None
            return rec["value"]

    def scan(self, scope: str, limit: int) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        with self._lock:
            for key, rec in list(self._data[scope].items()):
                if rec["expiresAt"] is not None and _now() > rec["expiresAt"]:
                    del self._data[scope][key]
                    continue
                out.append(
                    {
                        "key": key,
                        "value": rec["value"],
                        "meta": rec["meta"],
                        "embedding": rec["embedding"],
                    }
                )
                if len(out) >= limit:
                    break
        return out


class _RedisBackend:
    """Redis-backed KV for the ``session`` scope (native TTL)."""

    def __init__(self, url: str) -> None:
        import redis

        self._r = redis.Redis.from_url(url, decode_responses=True)
        # Fail fast if unreachable (NO_SILENT_FAILURES on misconfiguration).
        self._r.ping()

    @staticmethod
    def _k(scope: str, key: str) -> str:
        return f"knp:mem:{scope}:{key}"

    def put(
        self,
        scope: str,
        key: str,
        value: Any,
        meta: Dict[str, Any],
        ttl: Optional[int],
        embedding: Optional[List[float]],
    ) -> None:
        payload = json.dumps({"value": value, "meta": meta, "embedding": embedding})
        name = self._k(scope, key)
        if ttl:
            self._r.set(name, payload, ex=ttl)
        else:
            self._r.set(name, payload)

    def get(self, scope: str, key: str) -> Optional[Any]:
        raw = self._r.get(self._k(scope, key))
        if raw is None:
            return None
        return json.loads(raw)["value"]

    def scan(self, scope: str, limit: int) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        prefix = f"knp:mem:{scope}:"
        for name in self._r.scan_iter(match=prefix + "*", count=200):
            raw = self._r.get(name)
            if raw is None:
                continue
            rec = json.loads(raw)
            out.append(
                {
                    "key": name[len(prefix) :],
                    "value": rec["value"],
                    "meta": rec.get("meta", {}),
                    "embedding": rec.get("embedding"),
                }
            )
            if len(out) >= limit:
                break
        return out


class _SqlBackend:
    """SQL Server-backed durable KV for the ``agent``/``org`` scopes."""

    def put(
        self,
        scope: str,
        key: str,
        value: Any,
        meta: Dict[str, Any],
        ttl: Optional[int],
        embedding: Optional[List[float]],
    ) -> None:
        pool = db.get_pool()
        expires = _dt(_now() + ttl) if ttl else None
        value_json = json.dumps(value)
        meta_json = json.dumps(meta)
        embedding_json = json.dumps(embedding) if embedding is not None else None
        with pool.connection() as conn:
            conn.execute(
                """
                MERGE dbo.korenet_prime_memory WITH (HOLDLOCK) AS t
                USING (SELECT ? AS scope, ? AS mem_key) AS s
                    ON t.scope = s.scope AND t.mem_key = s.mem_key
                WHEN MATCHED THEN UPDATE SET
                    value = ?, meta = ?, embedding = ?, expires_at = ?,
                    updated_at = SYSUTCDATETIME()
                WHEN NOT MATCHED THEN INSERT
                    (scope, mem_key, value, meta, embedding, expires_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, SYSUTCDATETIME());
                """,
                (
                    scope,
                    key,
                    value_json,
                    meta_json,
                    embedding_json,
                    expires,
                    scope,
                    key,
                    value_json,
                    meta_json,
                    embedding_json,
                    expires,
                ),
            )

    def get(self, scope: str, key: str) -> Optional[Any]:
        pool = db.get_pool()
        with pool.connection() as conn:
            row = conn.execute(
                """
                SELECT value FROM dbo.korenet_prime_memory
                WHERE scope = ? AND mem_key = ?
                  AND (expires_at IS NULL OR expires_at > SYSUTCDATETIME())
                """,
                (scope, key),
            ).fetchone()
        if row is None:
            return None
        return row[0]

    def scan(self, scope: str, limit: int) -> List[Dict[str, Any]]:
        pool = db.get_pool()
        # Cap fetched candidates; semantic ranking happens in the fabric.
        cap = max(limit, 1000)
        with pool.connection() as conn:
            rows = conn.execute(
                f"""
                SELECT TOP ({cap:d}) mem_key, value, meta, embedding
                FROM dbo.korenet_prime_memory
                WHERE scope = ? AND (expires_at IS NULL OR expires_at > SYSUTCDATETIME())
                ORDER BY updated_at DESC
                """,
                (scope,),
            ).fetchall()
        out: List[Dict[str, Any]] = []
        for mem_key, value, meta, embedding in rows:
            out.append(
                {
                    "key": mem_key,
                    "value": value,
                    "meta": meta or {},
                    "embedding": embedding,
                }
            )
        return out


class _MemoryMcpBackend:
    """Durable backend bridging legacy (scope, key, value) records onto the
    canonical Knowledge Memory Fabric MCP server (``Tools/mcp-memory-server``)
    via JSON-RPC ``tools/call``.

    Writes go through the audited ``memory_store`` tool (immutable audit anchor
    + EventBus publication). Reads use ``memory_recent`` filtered back to the
    legacy scope/key shape. Canonical metadata is mandatory on every write —
    a record without it is refused (fail closed).
    """

    _REQUIRED_META = ("agentId", "tenantId", "classification", "correlationId")
    _SCOPE_MEMORY_TYPE = {
        "session": "episodic",
        "agent": "semantic",
        "org": "collective",
    }

    def __init__(self, url: str, timeout: float) -> None:
        self._url = url
        self._timeout = timeout

    def _call(self, tool: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        envelope = {
            "jsonrpc": "2.0",
            "id": str(uuid.uuid4()),
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        }
        request = urllib.request.Request(
            self._url,
            data=json.dumps(envelope).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self._timeout) as resp:
            body = json.loads(resp.read().decode("utf-8") or "{}")
        if body.get("error"):
            raise RuntimeError(
                f"memory MCP '{tool}' rejected the call: {body['error']}"
            )
        result = body.get("result") or {}
        content = result.get("content") or []
        if (
            content
            and isinstance(content[0], dict)
            and content[0].get("type") == "text"
        ):
            return json.loads(content[0].get("text") or "{}")
        return result

    def put(
        self,
        scope: str,
        key: str,
        value: Any,
        meta: Dict[str, Any],
        ttl: Optional[int],
        embedding: Optional[List[float]],
    ) -> None:
        missing = [f for f in self._REQUIRED_META if not (meta or {}).get(f)]
        if missing:
            raise ValueError(
                "canonical memory metadata missing required field(s): "
                + ", ".join(missing)
            )
        arguments: Dict[str, Any] = {
            "agentId": meta["agentId"],
            "memoryType": self._SCOPE_MEMORY_TYPE.get(scope, "semantic"),
            "content": json.dumps(
                {"scope": scope, "key": key, "value": value, "ttlSeconds": ttl}
            ),
            "metadata": {
                **meta,
                "scope": scope,
                "key": key,
                "expiresAt": (_now() + ttl) if ttl else None,
            },
            "correlationId": meta["correlationId"],
            "sourceCorrelationId": meta["correlationId"],
        }
        if embedding:
            arguments["embedding"] = embedding
        if meta.get("tags"):
            arguments["tags"] = meta["tags"]
        self._call("memory_store", arguments)

    def _rows(self, scope: str, limit: int) -> List[Dict[str, Any]]:
        memory_type = self._SCOPE_MEMORY_TYPE.get(scope)
        arguments: Dict[str, Any] = {"limit": min(max(limit, 50), 1000)}
        if memory_type:
            arguments["memoryType"] = memory_type
        result = self._call("memory_recent", arguments)
        rows = result.get("memories") or result.get("rows") or []
        now = _now()
        out: List[Dict[str, Any]] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            meta = row.get("metadata") or {}
            if meta.get("scope") != scope:
                continue
            expires = meta.get("expiresAt")
            if expires is not None and now > expires:
                continue
            try:
                stored = json.loads(row.get("content") or "{}")
            except (TypeError, ValueError):
                continue
            out.append(
                {
                    "key": meta.get("key"),
                    "value": stored.get("value"),
                    "meta": meta,
                    "embedding": row.get("embedding"),
                }
            )
        return out

    def get(self, scope: str, key: str) -> Optional[Any]:
        for rec in self._rows(scope, 200):
            if rec["key"] == key:
                return rec["value"]
        return None

    def scan(self, scope: str, limit: int) -> List[Dict[str, Any]]:
        return self._rows(scope, limit)[:limit]


class MemoryFabric:
    """Routes each scope to its preferred real backend, with in-memory fallback,
    and provides semantic (embedding) or lexical recall."""

    def __init__(self) -> None:
        self._inmem = _InMemoryBackend()
        self._redis = None
        self._pg = None
        self._mcp = None
        self._degraded: List[str] = []
        self._unavailable = _Unavailable()
        self._require_durable = durable_required()

        import logging as _logging
        import os as _os

        _log = _logging.getLogger("korenet-prime")
        self._mode = _os.getenv("KORENET_MEMORY_BACKEND_MODE", "auto").strip()
        if self._mode not in ("auto", "sqlserver"):
            raise ValueError("Unsupported configured memory backend mode")
        if self._mode == "sqlserver":
            if _os.getenv("REDIS_URL", "").strip():
                raise ValueError("SQL-only memory mode cannot also configure REDIS_URL")
            self._require_durable = True
            if db.is_configured():
                try:
                    if db.get_pool() is not None:
                        self._pg = _SqlBackend()
                except Exception as error:
                    self._degraded.append("sqlserver")
                    report_failure("korenet_prime.memory.sql_unavailable", error)
            return
        mcp_url = _os.getenv("MEMORY_MCP_URL", "").strip()
        if mcp_url:
            self._mcp = _MemoryMcpBackend(
                mcp_url, float(_os.getenv("MEMORY_MCP_TIMEOUT_SECONDS", "30"))
            )

        # Fail-open: if a configured backend is unreachable/misconfigured, log a
        # loud degradation event and fall back to in-memory rather than crash-
        # looping the service. Observability continues; persistence resumes when
        # the backend recovers + the pod restarts.
        redis_url = _os.getenv("REDIS_URL", "").strip()
        if redis_url:
            try:
                self._redis = _RedisBackend(redis_url)
            except Exception as exc:  # unreachable/bad Redis -> degrade
                self._redis = None
                self._degraded.append("redis")
                _log.warning(
                    json.dumps(
                        {
                            "korenet_event": {
                                "eventType": "korenet_prime.memory.redis_degraded",
                                "reasonType": type(exc).__name__,
                                "topic": "korenet-infrastructure-errors",
                                "severity": "MEDIUM",
                            },
                            "service": "korenet-prime",
                        }
                    )
                )
        if db.is_configured():
            try:
                db.get_pool()  # eager schema init
                self._pg = _SqlBackend()
            except Exception as exc:  # unreachable/bad SQL Server -> degrade
                self._pg = None
                self._degraded.append("sqlserver")
                _log.warning(
                    json.dumps(
                        {
                            "korenet_event": {
                                "eventType": "korenet_prime.memory.sqlserver_degraded",
                                "reasonType": type(exc).__name__,
                                "topic": "korenet-infrastructure-errors",
                                "severity": "MEDIUM",
                            },
                            "service": "korenet-prime",
                        }
                    )
                )

    # -- backend selection ---------------------------------------------------
    def _backend(self, scope: str):
        if self._mode == "sqlserver":
            if scope == "session":
                return self._inmem
            return self._pg if self._pg is not None else self._unavailable
        if scope == "session" and self._redis is not None:
            return self._redis
        # The canonical audited durable path (Knowledge Memory Fabric MCP)
        # takes precedence for durable scopes whenever it is configured.
        if scope in ("agent", "org") and self._mcp is not None:
            return self._mcp
        if scope in ("agent", "org") and self._pg is not None:
            return self._pg
        if scope in ("agent", "org") and self._require_durable:
            return self._unavailable
        return self._inmem

    def backends(self) -> Dict[str, str]:
        def name(scope: str) -> str:
            b = self._backend(scope)
            return type(b).__name__.lstrip("_")

        return {s: name(s) for s in VALID_SCOPES}

    def restore_required_sql(self) -> bool:
        """Recover authoritative SQL explicitly, without copying volatile records."""
        if not self._require_durable or self._pg is not None:
            return False
        if not db.is_configured():
            return False
        try:
            if db.get_pool() is None:
                return False
        except Exception as error:
            report_failure("korenet_prime.memory.sql_unavailable", error)
            return False
        self._pg = _SqlBackend()
        self._degraded = [name for name in self._degraded if name != "sqlserver"]
        return True

    def degraded(self) -> List[str]:
        """Backends that were configured but fell back to in-memory (fail-open)."""
        return list(self._degraded)

    @staticmethod
    def valid_scope(scope: str) -> bool:
        return scope in VALID_SCOPES

    # -- operations ----------------------------------------------------------
    def put(
        self,
        scope: str,
        key: str,
        value: Any,
        ttl: Optional[int],
        meta: Optional[Dict[str, Any]],
    ) -> bool:
        """Store a record. Returns True if an embedding was computed/stored."""
        if not self.valid_scope(scope):
            raise ValueError(f"unknown memory scope: {scope}")
        backend = self._backend(scope)
        if (
            scope in ("agent", "org")
            and self._require_durable
            and backend is self._inmem
        ):
            raise ValueError(
                "KORENET_MEMORY_REQUIRE_DURABLE is set but no durable backend "
                "(MEMORY_MCP_URL or SQL Server) is configured"
            )
        embedding = None
        if embeddings.is_configured():
            text = key + " " + json.dumps(value)
            embedding = embeddings.embed(text)
        backend.put(scope, key, value, meta or {}, ttl, embedding)
        return embedding is not None

    def get(self, scope: str, key: str) -> Optional[Any]:
        if not self.valid_scope(scope):
            raise ValueError(f"unknown memory scope: {scope}")
        return self._backend(scope).get(scope, key)

    def search(
        self, scope: str, query: str, limit: int
    ) -> Tuple[List[Dict[str, Any]], str]:
        """Return (results, mode). ``mode`` is 'semantic' or 'lexical'."""
        if not self.valid_scope(scope):
            raise ValueError(f"unknown memory scope: {scope}")
        candidates = self._backend(scope).scan(scope, limit=max(limit, 1000))

        query_vec = embeddings.embed(query) if embeddings.is_configured() else None
        if query_vec is not None:
            scored: List[Tuple[float, Dict[str, Any]]] = []
            for rec in candidates:
                emb = rec.get("embedding")
                score = embeddings.cosine(query_vec, emb) if emb else 0.0
                scored.append((score, rec))
            scored.sort(key=lambda t: t[0], reverse=True)
            results = [
                {
                    "key": rec["key"],
                    "value": rec["value"],
                    "meta": rec["meta"],
                    "score": round(score, 6),
                }
                for score, rec in scored[:limit]
                if score > 0.0
            ]
            return results, "semantic"

        # Lexical fallback.
        q = query.lower()
        results = []
        for rec in candidates:
            haystack = (rec["key"] + " " + json.dumps(rec["value"])).lower()
            if q in haystack:
                results.append(
                    {
                        "key": rec["key"],
                        "value": rec["value"],
                        "meta": rec["meta"],
                        "score": None,
                    }
                )
            if len(results) >= limit:
                break
        return results, "lexical"
