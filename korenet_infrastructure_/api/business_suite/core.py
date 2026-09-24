"""Shared core for the KoreNet Sovereign Business Suite.

Provides production-grade, no-stub primitives reused by every business module:

* :class:`BusinessEventPublisher` - persists an immutable, fail-gated, optionally
  Omega777-sealed domain event to the PostgreSQL audit-trail event store, then
  fans it out (best-effort, never blocking the data path) to Azure Service Bus,
  invalidates the Redis read cache, and raises Teams/Graph operational alerts.
* :class:`EntityStore` - a generic event-sourced CRUD aggregate over a single
  audit namespace (create / update / get / list / soft-delete) with full
  projection, so modules declare entities instead of re-implementing storage.
* analytics + dashboard helpers shared across modules.

The suite degrades gracefully in dev (volatile in-memory persistence, no Service
Bus connection string, no Redis) exactly like the rest of the KoreNet Python
API, so it runs locally per AGENTS.md without external services.
"""

from __future__ import annotations

import json
import logging
import os
import statistics
import threading
import time
from typing import Any, Callable, Dict, List, Optional

from fastapi import HTTPException

from ..business_module_base import (
    SOVEREIGN_STACK_VERSION,
    SOVEREIGN_TIERS,
    FailGateError,
    assert_not_stubbed,
    get_fabric_db,
    new_id,
    parse_payload,
    sovereign_seal,
    storage_backend,
    utc_now,
)

logger = logging.getLogger("KoreNet.BusinessSuite")

SUITE_SOURCE = "korenet-business-suite"
BUSINESS_TOPIC = os.environ.get("BUSINESS_SUITE_TOPIC", "korenet-business-events")
BUSINESS_ERROR_TOPIC = os.environ.get(
    "BUSINESS_SUITE_ERROR_TOPIC", "korenet-infrastructure-errors"
)

# Cache key namespace + default TTL for projected module state.
CACHE_PREFIX = os.environ.get("BUSINESS_SUITE_CACHE_PREFIX", "bizsuite")
CACHE_TTL_SECONDS = int(os.environ.get("BUSINESS_SUITE_CACHE_TTL", "30"))

# -- Lazy, process-wide integration singletons --------------------------------
_eventbus_lock = threading.Lock()
_eventbus: Any = None
_eventbus_failed = False


def _resolve_redis_url() -> str:
    """Resolve an Azure Cache for Redis connection URL.

    Priority:
      1. An explicit URL env var (``KORENET_REDIS_URL`` is the repo standard;
         ``REDIS_URL`` / ``REDIS_CONNECTION_STRING`` accepted as aliases). For
         Azure Cache for Redis this is a TLS
         ``rediss://:<accesskey>@<name>.redis.cache.windows.net:6380/0`` string
         sourced from the ``redis-connection-string`` Key Vault secret.
      2. Discrete host/password env vars (``REDIS_HOST`` + ``REDIS_PASSWORD`` /
         ``AZURE_REDIS_HOST`` + ``AZURE_REDIS_KEY``), from which an Azure TLS
         ``rediss://`` URL on port 6380 is constructed.
    Returns an empty string when nothing is configured (cache disabled).
    """
    url = (
        os.environ.get("KORENET_REDIS_URL")
        or os.environ.get("REDIS_URL")
        or os.environ.get("REDIS_CONNECTION_STRING")
    )
    if url:
        return url.strip()

    host = os.environ.get("REDIS_HOST") or os.environ.get("AZURE_REDIS_HOST")
    password = os.environ.get("REDIS_PASSWORD") or os.environ.get("AZURE_REDIS_KEY")
    if host:
        port = os.environ.get("REDIS_PORT") or os.environ.get("AZURE_REDIS_PORT") or "6380"
        db = os.environ.get("REDIS_DB", "0")
        scheme = "redis" if port == "6379" else "rediss"  # Azure mandates TLS on 6380
        cred = f":{password}@" if password else ""
        return f"{scheme}://{cred}{host}:{port}/{db}"
    return ""


def redis_configured() -> bool:
    return bool(_resolve_redis_url())


class _RedisCache:
    """Process-wide Azure Cache for Redis client with reconnect + graceful fallback.

    Best-effort read-through cache for projected module state. Every operation
    degrades to a no-op (never raises) when Redis is unavailable, and a transient
    outage triggers exponential-backoff reconnection rather than a permanent
    latch-off, so production caching self-heals.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._client: Any = None
        self._url = _resolve_redis_url()
        self._connected = False
        self._attempts = 0
        self._last_attempt = 0.0
        self._reconnect_base = 5.0
        self._max_backoff = 120.0
        self.hits = 0
        self.misses = 0
        self.errors = 0
        if self._url:
            self._connect()

    def _connect(self) -> bool:
        try:
            import redis  # type: ignore

            self._client = redis.from_url(
                self._url,
                socket_connect_timeout=float(os.environ.get("REDIS_CONNECT_TIMEOUT", "2")),
                socket_timeout=float(os.environ.get("REDIS_SOCKET_TIMEOUT", "1.5")),
                retry_on_timeout=True,
                health_check_interval=30,
                decode_responses=True,
            )
            self._client.ping()
            self._connected = True
            self._attempts = 0
            logger.info("Business Suite Redis cache connected")
            return True
        except Exception as exc:  # noqa: BLE001 - cache is best-effort only
            self._client = None
            self._connected = False
            self._attempts += 1
            self._last_attempt = time.time()
            logger.info("Business Suite Redis cache unavailable: %s", exc)
            return False

    def _ensure(self) -> bool:
        if self._connected:
            return True
        if not self._url:
            return False
        backoff = min(self._reconnect_base * (2 ** min(self._attempts, 5)), self._max_backoff)
        if time.time() - self._last_attempt < backoff:
            return False
        with self._lock:
            if self._connected:
                return True
            return self._connect()

    def _drop(self) -> None:
        self._connected = False
        self._last_attempt = time.time()

    @property
    def enabled(self) -> bool:
        return bool(self._url)

    def ping(self) -> bool:
        if not self._ensure():
            return False
        try:
            return bool(self._client.ping())
        except Exception:  # noqa: BLE001
            self._drop()
            return False

    def get_json(self, key: str) -> Any:
        if not self._ensure():
            return None
        try:
            raw = self._client.get(key)
            if raw is None:
                self.misses += 1
                return None
            self.hits += 1
            return json.loads(raw)
        except Exception as exc:  # noqa: BLE001
            self.errors += 1
            self._drop()
            logger.debug("Redis get failed key=%s: %s", key, exc)
            return None

    def set_json(self, key: str, value: Any, ttl: int = CACHE_TTL_SECONDS) -> None:
        if not self._ensure():
            return
        try:
            self._client.setex(key, ttl, json.dumps(value, default=str))
        except Exception as exc:  # noqa: BLE001
            self.errors += 1
            self._drop()
            logger.debug("Redis set failed key=%s: %s", key, exc)

    def delete(self, *keys: str) -> None:
        if not keys or not self._ensure():
            return
        try:
            self._client.delete(*keys)
        except Exception as exc:  # noqa: BLE001
            self.errors += 1
            self._drop()
            logger.debug("Redis delete failed keys=%s: %s", keys, exc)

    def stream_add(self, stream: str, payload: Dict[str, Any], maxlen: int = 10000) -> bool:
        """Append to a Redis Stream (XADD) for the event mesh. Best-effort."""
        if not self._ensure():
            return False
        try:
            self._client.xadd(
                stream, {"data": json.dumps(payload, default=str)},
                maxlen=maxlen, approximate=True,
            )
            return True
        except Exception as exc:  # noqa: BLE001
            self.errors += 1
            self._drop()
            logger.debug("Redis stream xadd failed stream=%s: %s", stream, exc)
            return False

    def info(self) -> Dict[str, Any]:
        return {
            "configured": self.enabled,
            "connected": self._connected if self.enabled else False,
            "hits": self.hits,
            "misses": self.misses,
            "errors": self.errors,
            "reconnect_attempts": self._attempts,
        }


_cache_singleton_lock = threading.Lock()
_cache: Optional[_RedisCache] = None


def get_cache() -> _RedisCache:
    """Return the process-wide Business Suite Redis cache (lazy singleton)."""
    global _cache
    if _cache is not None:
        return _cache
    with _cache_singleton_lock:
        if _cache is None:
            _cache = _RedisCache()
    return _cache


def _events_key(module: str) -> str:
    return f"{CACHE_PREFIX}:{module}:events"


def read_events(module: str, *, limit: int = 50000, fresh: bool = False) -> List[Dict[str, Any]]:
    """Return a module's audit events (chronological), Redis read-through cached.

    Used by modules that read the raw event stream directly rather than via an
    :class:`EntityStore` (e.g. the Neobank ledger and Accounting journals). Set
    ``fresh=True`` to bypass the cache for money-critical reads (balance/funds
    checks) so a stale cached projection can never authorise an overdraft.
    """
    cache = get_cache()
    key = _events_key(module)
    if not fresh:
        cached = cache.get_json(key)
        if isinstance(cached, list):
            return cached
    events = get_fabric_db().get_audit_trail(module=module, limit=limit)
    events = sorted(events, key=lambda e: e.get("timestamp", ""))
    cache.set_json(key, events)
    return events


def invalidate_module(module: str) -> None:
    """Drop both the projected-state and raw-event caches for a module."""
    get_cache().delete(f"{CACHE_PREFIX}:{module}:state", _events_key(module))


def _get_eventbus() -> Any:
    """Return a shared :class:`EventBusConnector`, or ``None`` if unavailable.

    Construction is attempted once; failures (missing SDK / connection string)
    are remembered so the data path never repeatedly pays the cost.
    """
    global _eventbus, _eventbus_failed
    if _eventbus is not None or _eventbus_failed:
        return _eventbus
    with _eventbus_lock:
        if _eventbus is not None or _eventbus_failed:
            return _eventbus
        try:
            from ...middleware.event_bus_connector import EventBusConnector

            _eventbus = EventBusConnector()
        except Exception as exc:  # noqa: BLE001 - bus is best-effort only
            logger.info("Business Suite Service Bus unavailable: %s", exc)
            _eventbus_failed = True
    return _eventbus


def _raise_teams_alert(subject: str, payload: Dict[str, Any]) -> None:
    """Best-effort Teams/Graph operational alert for high-signal events."""
    try:
        eb = _get_eventbus()
        if eb is None:
            return
        # Route through the bus ? Teams fan-out the platform already wires up.
        eb.publish(
            os.environ.get("BUSINESS_SUITE_ALERT_TOPIC", BUSINESS_TOPIC),
            {"subject": subject, "alert": True, **payload},
        )
    except Exception as exc:  # noqa: BLE001
        logger.debug("Teams alert suppressed (%s): %s", subject, exc)


class BusinessEventPublisher:
    """Durable-first, fan-out-second event publisher for business modules."""

    def __init__(self, module: str, *, topic: str = BUSINESS_TOPIC) -> None:
        self.module = module
        self.topic = topic

    def publish(
        self,
        action: str,
        entity_id: str,
        payload: Dict[str, Any],
        *,
        seal: bool = False,
        seal_type: Optional[str] = None,
        alert: bool = False,
        invalidate_cache: bool = True,
    ) -> Dict[str, Any]:
        """Persist + fan-out a domain event. Returns delivery metadata.

        Order of operations (durability first):
          1. Fail-gate the payload (reject mock/stub/simulation content).
          2. Enforce the KoreNet = LIFE invariant (fail-closed in enforce mode)
             and embed the LICK-anchored ``__life__`` proof in the event record.
          3. Persist an immutable audit-trail event (optionally Omega777-sealed).
          4. Best-effort fan-out across the sovereign event mesh (Service Bus,
             Event Hub, Event Grid, Redis Streams, Teams/Graph).
          5. Best-effort Redis cache invalidation for this module namespace.
        """
        try:
            assert_not_stubbed(payload)
        except FailGateError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        # KoreNet = LIFE. Gate (enforce mode, fail-closed) + stamp every write.
        from .life import enforce_life, new_correlation_id

        correlation_id = new_correlation_id(payload)
        life_envelope = enforce_life(
            self.module, action, correlation_id, state_changing=True
        )

        record = dict(payload)
        record["__life__"] = life_envelope
        seal_envelope = None
        if seal:
            seal_envelope = sovereign_seal(entity_id, seal_type or action, payload)
            record["__seal__"] = seal_envelope

        audit_id = get_fabric_db().save_audit(
            action=action,
            entity_id=entity_id,
            details=json.dumps(record, default=str),
            module=self.module,
        )

        # Fan out across the unified sovereign event mesh (best-effort).
        from .integration import get_mesh

        envelope = {
            "source": SUITE_SOURCE,
            "module": self.module,
            "action": action,
            "entityId": entity_id,
            "auditId": audit_id,
            "correlationId": correlation_id,
            "sealed": bool(seal_envelope and seal_envelope.get("sealed")),
            "life": life_envelope,
            "payload": payload,
        }
        try:
            mesh_status = get_mesh().publish_event(self.topic, envelope, alert=alert)
        except Exception as exc:  # noqa: BLE001 - mesh must never break the write
            logger.warning("Mesh fan-out failed module=%s action=%s: %s",
                           self.module, action, exc)
            mesh_status = {"service_bus": "error"}

        if invalidate_cache:
            self.invalidate_cache()

        return {
            "auditId": audit_id,
            "busStatus": mesh_status.get("service_bus", "skipped"),
            "mesh": mesh_status,
            "life": {
                "rule": life_envelope.get("rule"),
                "state": life_envelope.get("state"),
                "mode": life_envelope.get("mode"),
                "anchored": life_envelope.get("anchored"),
            },
            "correlationId": correlation_id,
            "sealed": bool(seal_envelope and seal_envelope.get("sealed")),
        }

    def cache_key(self) -> str:
        return f"{CACHE_PREFIX}:{self.module}:state"

    def invalidate_cache(self) -> None:
        get_cache().delete(self.cache_key())


# ?? Generic event-sourced entity aggregate ???????????????????????????????????
Reducer = Callable[[Dict[str, Dict[str, Any]], str, Dict[str, Any], Dict[str, Any]], None]


class EntityStore:
    """Generic event-sourced CRUD aggregate over one audit namespace.

    Each event ``CREATE`` / ``UPDATE`` / ``DELETE`` (action names supplied by the
    caller) is persisted and fanned out via :class:`BusinessEventPublisher`, then
    replayed in chronological order to project current state. Modules with bespoke
    actions (e.g. BPM transitions, ticket comments) register extra reducers.
    """

    def __init__(
        self,
        module: str,
        *,
        id_prefix: str,
        entity_key: str,
        created_action: str,
        updated_action: str,
        deleted_action: Optional[str] = None,
        topic: str = BUSINESS_TOPIC,
        seal_on_write: bool = True,
        extra_reducers: Optional[Dict[str, Reducer]] = None,
    ) -> None:
        self.module = module
        self.id_prefix = id_prefix
        self.entity_key = entity_key
        self.created_action = created_action
        self.updated_action = updated_action
        self.deleted_action = deleted_action
        self.seal_on_write = seal_on_write
        self.publisher = BusinessEventPublisher(module, topic=topic)
        self._extra_reducers = extra_reducers or {}

    # -- read side ------------------------------------------------------------
    def project(self, *, include_deleted: bool = False, limit: int = 20000) -> Dict[str, Dict[str, Any]]:
        # Read-through Azure Redis cache for EVERY module (including those with
        # custom reducers). Projected state is always a JSON-serialisable dict;
        # writes invalidate the key, so cache hits are coherent across replicas.
        cache = get_cache()
        cached = cache.get_json(self.cache_key())
        if isinstance(cached, dict):
            return self._filter_deleted(cached, include_deleted)

        events = get_fabric_db().get_audit_trail(module=self.module, limit=limit)
        events = sorted(events, key=lambda e: e.get("timestamp", ""))
        state: Dict[str, Dict[str, Any]] = {}
        for event in events:
            action = (event.get("action") or "").upper()
            entity_id = event.get("entity_id") or ""
            payload = parse_payload(event.get("details", ""))
            if action == self.created_action.upper():
                state[entity_id] = payload
            elif action == self.updated_action.upper() and entity_id in state:
                state[entity_id].update(payload)
            elif self.deleted_action and action == self.deleted_action.upper() and entity_id in state:
                state[entity_id]["status"] = "deleted"
                state[entity_id]["deleted_at"] = payload.get("deleted_at", utc_now())
            else:
                reducer = self._extra_reducers.get(action)
                if reducer is not None:
                    reducer(state, entity_id, payload, event)

        cache.set_json(self.cache_key(), state)
        return self._filter_deleted(state, include_deleted)

    def cache_key(self) -> str:
        return self.publisher.cache_key()

    @staticmethod
    def _filter_deleted(state: Dict[str, Dict[str, Any]], include_deleted: bool) -> Dict[str, Dict[str, Any]]:
        if include_deleted:
            return state
        return {k: v for k, v in state.items() if str(v.get("status", "")).lower() != "deleted"}

    def get(self, entity_id: str) -> Dict[str, Any]:
        state = self.project(include_deleted=True)
        entity = state.get(entity_id)
        if entity is None or str(entity.get("status", "")).lower() == "deleted":
            raise HTTPException(status_code=404, detail=f"{self.module}: not found: {entity_id}")
        return entity

    def list(self, *, filters: Optional[Dict[str, Any]] = None, sort_desc_by: str = "updated_at") -> List[Dict[str, Any]]:
        items = list(self.project().values())
        if filters:
            for key, val in filters.items():
                if val is None or val == "":
                    continue
                items = [i for i in items if str(i.get(key, "")).lower() == str(val).lower()]
        items.sort(key=lambda i: i.get(sort_desc_by, ""), reverse=True)
        return items

    def count(self) -> int:
        return len(self.project())

    # -- write side -----------------------------------------------------------
    def create(self, data: Dict[str, Any], *, alert: bool = False) -> Dict[str, Any]:
        entity_id = data.get(self.entity_key) or new_id(self.id_prefix)
        now = utc_now()
        entity = {self.entity_key: entity_id, "status": data.get("status", "active"), **data}
        entity[self.entity_key] = entity_id
        entity.setdefault("created_at", now)
        entity["updated_at"] = now
        delivery = self.publisher.publish(
            self.created_action, entity_id, entity, seal=self.seal_on_write, alert=alert
        )
        entity["_delivery"] = delivery
        return entity

    def update(self, entity_id: str, updates: Dict[str, Any], *, alert: bool = False) -> Dict[str, Any]:
        current = self.get(entity_id)
        clean = {k: v for k, v in updates.items() if v is not None}
        clean["updated_at"] = utc_now()
        delivery = self.publisher.publish(
            self.updated_action, entity_id, clean, seal=self.seal_on_write, alert=alert
        )
        merged = {**current, **clean, "_delivery": delivery}
        return merged

    def delete(self, entity_id: str) -> Dict[str, Any]:
        self.get(entity_id)
        if not self.deleted_action:
            raise HTTPException(status_code=405, detail=f"{self.module}: delete not supported")
        delivery = self.publisher.publish(
            self.deleted_action, entity_id, {"deleted_at": utc_now()}, seal=self.seal_on_write
        )
        return {self.entity_key: entity_id, "status": "deleted", "_delivery": delivery}

    def emit(self, action: str, entity_id: str, payload: Dict[str, Any], *, seal: bool = True, alert: bool = False) -> Dict[str, Any]:
        """Persist a bespoke (non-CRUD) domain event for this module."""
        return self.publisher.publish(action, entity_id, payload, seal=seal, alert=alert)


# ?? Shared module helpers ?????????????????????????????????????????????????????
def module_health(module: str, module_name: str, entities: int) -> Dict[str, Any]:
    """Standard sovereign health envelope for a business module."""
    return {
        "status": "ok",
        "module": module_name,
        "entities": entities,
        "storage": storage_backend(module),
        "serviceBus": "configured" if os.environ.get("SERVICE_BUS_CONNECTION_STRING") else "unset",
        "redisCache": get_cache().info(),
        "sovereignStackVersion": SOVEREIGN_STACK_VERSION,
        "tiers": SOVEREIGN_TIERS,
        "failgate": "strict",
        "timestamp": utc_now(),
    }


def status_breakdown(items: List[Dict[str, Any]], key: str = "status") -> Dict[str, int]:
    out: Dict[str, int] = {}
    for it in items:
        k = str(it.get(key, "unknown")).lower()
        out[k] = out.get(k, 0) + 1
    return out


def numeric_insights(values: List[float]) -> Dict[str, Any]:
    """Real descriptive analytics + simple z-score anomaly flags over a series."""
    clean = [float(v) for v in values if isinstance(v, (int, float))]
    if not clean:
        return {"count": 0, "sum": 0.0, "mean": 0.0, "stdev": 0.0, "min": 0.0, "max": 0.0, "anomalies": []}
    mean = statistics.fmean(clean)
    stdev = statistics.pstdev(clean) if len(clean) > 1 else 0.0
    anomalies = []
    if stdev > 0:
        for v in clean:
            z = (v - mean) / stdev
            if abs(z) >= 2.5:
                anomalies.append({"value": v, "zScore": round(z, 3)})
    return {
        "count": len(clean),
        "sum": round(sum(clean), 4),
        "mean": round(mean, 4),
        "stdev": round(stdev, 4),
        "min": min(clean),
        "max": max(clean),
        "anomalies": anomalies,
    }
