"""Unified Agent Memory Fabric (foundation capability #2) — full backends.

Scopes:
  * ``session`` — ephemeral, TTL-oriented. Prefers Redis (native TTL); falls back
    to the in-memory backend when Redis is not configured.
  * ``agent``   — per-agent durable. Prefers Postgres; in-memory fallback.
  * ``org``     — shared durable. Prefers Postgres; in-memory fallback.

Recall is semantic when Azure OpenAI embeddings are configured (cosine ranking
over stored vectors) and lexical (substring) otherwise. Every write stores an
embedding when the embeddings client is available, so semantic recall works
across all three backends.
"""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import db
import embeddings

VALID_SCOPES = ("session", "agent", "org")


def _now() -> float:
    return time.time()


def _dt(expires_epoch: Optional[float]):
    if expires_epoch is None:
        return None
    return datetime.fromtimestamp(expires_epoch, tz=timezone.utc)


class _InMemoryBackend:
    """Thread-safe in-memory KV with TTL and stored embeddings."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._data: Dict[str, Dict[str, Dict[str, Any]]] = {
            s: {} for s in VALID_SCOPES
        }

    def put(self, scope: str, key: str, value: Any, meta: Dict[str, Any],
            ttl: Optional[int], embedding: Optional[List[float]]) -> None:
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

    def put(self, scope: str, key: str, value: Any, meta: Dict[str, Any],
            ttl: Optional[int], embedding: Optional[List[float]]) -> None:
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
                    "key": name[len(prefix):],
                    "value": rec["value"],
                    "meta": rec.get("meta", {}),
                    "embedding": rec.get("embedding"),
                }
            )
            if len(out) >= limit:
                break
        return out


class _PostgresBackend:
    """Postgres-backed durable KV for the ``agent``/``org`` scopes."""

    def put(self, scope: str, key: str, value: Any, meta: Dict[str, Any],
            ttl: Optional[int], embedding: Optional[List[float]]) -> None:
        pool = db.get_pool()
        expires = _dt(_now() + ttl) if ttl else None
        with pool.connection() as conn:
            conn.execute(
                """
                INSERT INTO korenet_prime_memory
                    (scope, mem_key, value, meta, embedding, expires_at, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, now())
                ON CONFLICT (scope, mem_key) DO UPDATE SET
                    value = EXCLUDED.value,
                    meta = EXCLUDED.meta,
                    embedding = EXCLUDED.embedding,
                    expires_at = EXCLUDED.expires_at,
                    updated_at = now()
                """,
                (
                    scope,
                    key,
                    json.dumps(value),
                    json.dumps(meta),
                    json.dumps(embedding) if embedding is not None else None,
                    expires,
                ),
            )

    def get(self, scope: str, key: str) -> Optional[Any]:
        pool = db.get_pool()
        with pool.connection() as conn:
            row = conn.execute(
                """
                SELECT value FROM korenet_prime_memory
                WHERE scope = %s AND mem_key = %s
                  AND (expires_at IS NULL OR expires_at > now())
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
                """
                SELECT mem_key, value, meta, embedding
                FROM korenet_prime_memory
                WHERE scope = %s AND (expires_at IS NULL OR expires_at > now())
                ORDER BY updated_at DESC
                LIMIT %s
                """,
                (scope, cap),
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


class MemoryFabric:
    """Routes each scope to its preferred real backend, with in-memory fallback,
    and provides semantic (embedding) or lexical recall."""

    def __init__(self) -> None:
        self._inmem = _InMemoryBackend()
        self._redis = None
        self._pg = None
        self._degraded: List[str] = []

        import logging as _logging
        import os as _os

        _log = _logging.getLogger("korenet-prime")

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
                _log.warning(json.dumps({
                    "korenet_event": {
                        "eventType": "korenet_prime.memory.redis_degraded",
                        "reason": str(exc)[:200],
                        "topic": "korenet-infrastructure-errors",
                        "severity": "MEDIUM",
                    },
                    "service": "korenet-prime",
                }))
        if db.is_configured():
            try:
                db.get_pool()  # eager schema init
                self._pg = _PostgresBackend()
            except Exception as exc:  # unreachable/bad Postgres -> degrade
                self._pg = None
                self._degraded.append("postgres")
                _log.warning(json.dumps({
                    "korenet_event": {
                        "eventType": "korenet_prime.memory.postgres_degraded",
                        "reason": str(exc)[:200],
                        "topic": "korenet-infrastructure-errors",
                        "severity": "MEDIUM",
                    },
                    "service": "korenet-prime",
                }))

    # -- backend selection ---------------------------------------------------
    def _backend(self, scope: str):
        if scope == "session" and self._redis is not None:
            return self._redis
        if scope in ("agent", "org") and self._pg is not None:
            return self._pg
        return self._inmem

    def backends(self) -> Dict[str, str]:
        def name(scope: str) -> str:
            b = self._backend(scope)
            return type(b).__name__.lstrip("_")

        return {s: name(s) for s in VALID_SCOPES}

    def degraded(self) -> List[str]:
        """Backends that were configured but fell back to in-memory (fail-open)."""
        return list(self._degraded)

    @staticmethod
    def valid_scope(scope: str) -> bool:
        return scope in VALID_SCOPES

    # -- operations ----------------------------------------------------------
    def put(self, scope: str, key: str, value: Any, ttl: Optional[int],
            meta: Optional[Dict[str, Any]]) -> bool:
        """Store a record. Returns True if an embedding was computed/stored."""
        if not self.valid_scope(scope):
            raise ValueError(f"unknown memory scope: {scope}")
        embedding = None
        if embeddings.is_configured():
            text = key + " " + json.dumps(value)
            embedding = embeddings.embed(text)
        self._backend(scope).put(scope, key, value, meta or {}, ttl, embedding)
        return embedding is not None

    def get(self, scope: str, key: str) -> Optional[Any]:
        if not self.valid_scope(scope):
            raise ValueError(f"unknown memory scope: {scope}")
        return self._backend(scope).get(scope, key)

    def search(self, scope: str, query: str, limit: int) -> Tuple[List[Dict[str, Any]], str]:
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
