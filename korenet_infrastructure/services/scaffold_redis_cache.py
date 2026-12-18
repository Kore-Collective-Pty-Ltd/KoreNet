"""Azure Cache for Redis mirror for ScaffoldStore records (write-through, durable)."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.ScaffoldRedis")

_KEY_PREFIX = os.environ.get("KORENET_SCAFFOLD_REDIS_PREFIX", "korenet:scaffold")
_INDEX_SUFFIX = ":index"
_DEFAULT_TTL = int(os.environ.get("KORENET_SCAFFOLD_REDIS_TTL", "0"))


def resolve_redis_url() -> str:
    """Resolve Redis URL from repo-standard and .NET-style env vars."""
    url = (
        os.environ.get("KORENET_REDIS_URL")
        or os.environ.get("REDIS_URL")
        or os.environ.get("REDIS_CONNECTION_STRING")
        or os.environ.get("ConnectionStrings__Redis")
        or os.environ.get("Redis__ConnectionString")
    )
    if url:
        from korenet_infrastructure.services.redis_url import normalize_redis_url
        return normalize_redis_url(url)

    host = os.environ.get("REDIS_HOST") or os.environ.get("AZURE_REDIS_HOST")
    password = os.environ.get("REDIS_PASSWORD") or os.environ.get("AZURE_REDIS_KEY")
    if host:
        port = os.environ.get("REDIS_PORT") or os.environ.get("AZURE_REDIS_PORT") or "6380"
        db = os.environ.get("REDIS_DB", "0")
        scheme = "redis" if port == "6379" else "rediss"
        cred = f":{password}@" if password else ""
        return f"{scheme}://{cred}{host}:{port}/{db}"
    return ""


def redis_configured() -> bool:
    if os.environ.get("KORENET_SCAFFOLD_REDIS_DISABLED", "").lower() in ("1", "true", "yes"):
        return False
    return bool(resolve_redis_url())


def _record_key(service_name: str, item_id: str) -> str:
    safe_id = item_id.replace(" ", "_")
    return f"{_KEY_PREFIX}:{service_name}:{safe_id}"


def _index_key(service_name: str) -> str:
    return f"{_KEY_PREFIX}:{service_name}{_INDEX_SUFFIX}"


class ScaffoldRedisMirror:
    """Process-wide best-effort Redis mirror; never raises to callers."""

    _lock = threading.Lock()
    _instance: Optional["ScaffoldRedisMirror"] = None

    def __init__(self) -> None:
        self._client: Any = None
        self._url = resolve_redis_url()
        self._connected = False
        self._attempts = 0
        self._last_attempt = 0.0
        self._reconnect_base = 5.0
        self._max_backoff = 120.0
        if self._url:
            self._connect()

    @classmethod
    def shared(cls) -> "ScaffoldRedisMirror":
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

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
            logger.info("Scaffold Redis mirror connected")
            return True
        except Exception as exc:  # noqa: BLE001
            self._client = None
            self._connected = False
            self._attempts += 1
            self._last_attempt = time.time()
            logger.info("Scaffold Redis mirror unavailable: %s", exc)
            return False

    def _ensure(self) -> bool:
        if not self._url or os.environ.get("KORENET_SCAFFOLD_REDIS_DISABLED", "").lower() in (
            "1",
            "true",
            "yes",
        ):
            return False
        if self._connected:
            return True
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

    def set_record(
        self,
        service_name: str,
        item_id: str,
        payload: Dict[str, Any],
        *,
        ttl: Optional[int] = None,
    ) -> bool:
        if not self._ensure():
            return False
        key = _record_key(service_name, item_id)
        index = _index_key(service_name)
        ttl_seconds = _DEFAULT_TTL if ttl is None else ttl
        try:
            body = json.dumps(payload, default=str)
            if ttl_seconds > 0:
                self._client.setex(key, ttl_seconds, body)
            else:
                self._client.set(key, body)
            self._client.sadd(index, item_id)
            return True
        except Exception as exc:  # noqa: BLE001
            self._drop()
            logger.debug("Scaffold Redis set failed %s: %s", key, exc)
            return False

    def get_record(self, service_name: str, item_id: str) -> Optional[Dict[str, Any]]:
        if not self._ensure():
            return None
        key = _record_key(service_name, item_id)
        try:
            raw = self._client.get(key)
            if raw is None:
                return None
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        except Exception as exc:  # noqa: BLE001
            self._drop()
            logger.debug("Scaffold Redis get failed %s: %s", key, exc)
            return None

    def delete_record(self, service_name: str, item_id: str) -> bool:
        if not self._ensure():
            return False
        key = _record_key(service_name, item_id)
        index = _index_key(service_name)
        try:
            self._client.delete(key)
            self._client.srem(index, item_id)
            return True
        except Exception as exc:  # noqa: BLE001
            self._drop()
            logger.debug("Scaffold Redis delete failed %s: %s", key, exc)
            return False

    def list_records(self, service_name: str) -> List[Dict[str, Any]]:
        if not self._ensure():
            return []
        index = _index_key(service_name)
        try:
            item_ids = self._client.smembers(index)
            out: List[Dict[str, Any]] = []
            for item_id in sorted(item_ids):
                record = self.get_record(service_name, item_id)
                if record is not None:
                    out.append(record)
            return out
        except Exception as exc:  # noqa: BLE001
            self._drop()
            logger.debug("Scaffold Redis list failed %s: %s", index, exc)
            return []
