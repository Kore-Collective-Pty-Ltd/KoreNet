"""
KoreNet Redis Rate Limiting Backend

Real Redis-backed token bucket implementation for distributed rate limiting.

Features:
- Lua-scripted atomic token bucket operations in Redis
- Sliding window counters stored in Redis sorted sets
- Automatic fallback to in-memory with periodic Redis reconnection
- Per-tenant rate limits synced across all workers
- Rate limit metrics persisted in Redis for dashboard aggregation
- Connection health monitoring with exponential backoff reconnect
"""

import logging
import time
import threading
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from korenet_infrastructure.services.redis_url import normalize_redis_url

logger = logging.getLogger("KoreNet.RedisRateBackend")


# Lua script for atomic token bucket consume in Redis
TOKEN_BUCKET_LUA = """
local key = KEYS[1]
local max_tokens = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

local bucket = redis.call('HMGET', key, 'tokens', 'last_refill', 'total_req', 'total_ok', 'total_rej')
local tokens = tonumber(bucket[1]) or max_tokens
local last_refill = tonumber(bucket[2]) or now
local total_req = tonumber(bucket[3]) or 0
local total_ok = tonumber(bucket[4]) or 0
local total_rej = tonumber(bucket[5]) or 0

-- Refill tokens
local elapsed = now - last_refill
tokens = math.min(max_tokens, tokens + elapsed * refill_rate)

total_req = total_req + 1

local allowed = 0
if tokens >= 1 then
    tokens = tokens - 1
    total_ok = total_ok + 1
    allowed = 1
else
    total_rej = total_rej + 1
end

redis.call('HMSET', key, 'tokens', tokens, 'last_refill', now, 'total_req', total_req, 'total_ok', total_ok, 'total_rej', total_rej)
redis.call('EXPIRE', key, 300)

return {allowed, math.floor(tokens), total_req, total_ok, total_rej}
"""

# Lua script for read-only status check
STATUS_LUA = """
local key = KEYS[1]
local max_tokens = tonumber(ARGV[1])
local refill_rate = tonumber(ARGV[2])
local now = tonumber(ARGV[3])

local bucket = redis.call('HMGET', key, 'tokens', 'last_refill', 'total_req', 'total_ok', 'total_rej')
if not bucket[1] then
    return {max_tokens, 0, 0, 0, 0}
end

local tokens = tonumber(bucket[1])
local last_refill = tonumber(bucket[2]) or now
local total_req = tonumber(bucket[3]) or 0
local total_ok = tonumber(bucket[4]) or 0
local total_rej = tonumber(bucket[5]) or 0

local elapsed = now - last_refill
tokens = math.min(max_tokens, tokens + elapsed * refill_rate)

return {math.floor(tokens), total_req, total_ok, total_rej, 1}
"""

# Lua script for sliding window count
WINDOW_COUNT_LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])

redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
local count = redis.call('ZCARD', key)
return count
"""


@dataclass
class RedisRateConfig:
    """Configuration for Redis rate limiting backend."""
    redis_url: str = ""
    key_prefix: str = "korenet:ratelimit"
    reconnect_interval_seconds: float = 30.0
    max_reconnect_attempts: int = 10
    connection_timeout_seconds: float = 5.0
    socket_timeout_seconds: float = 2.0


@dataclass
class RateBucketState:
    """State of a rate limit bucket from Redis."""
    allowed: bool = False
    remaining: int = 0
    total_requests: int = 0
    total_allowed: int = 0
    total_rejected: int = 0
    backend: str = "memory"
    window_requests: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "allowed": self.allowed,
            "remaining": self.remaining,
            "total_requests": self.total_requests,
            "total_allowed": self.total_allowed,
            "total_rejected": self.total_rejected,
            "backend": self.backend,
            "window_requests": self.window_requests,
        }


class RedisRateBackend:
    """
    Real Redis-backed rate limiting with Lua-scripted atomic operations.

    Uses Redis hash keys for token buckets and sorted sets for sliding
    window counters. Falls back to in-memory with periodic reconnection
    attempts when Redis is unavailable.
    """

    def __init__(self, config: Optional[RedisRateConfig] = None) -> None:
        self._config = config or RedisRateConfig()
        self._redis = None
        self._connected = False
        self._consume_script = None
        self._status_script = None
        self._window_script = None
        self._reconnect_attempts = 0
        self._last_reconnect_attempt = 0.0
        self._lock = threading.Lock()

        # In-memory fallback state
        self._memory_buckets: Dict[str, Dict[str, float]] = {}
        self._total_redis_ops = 0
        self._total_fallback_ops = 0

        if self._config.redis_url:
            self._try_connect()

        logger.info("RedisRateBackend initialized (connected=%s, url=%s)",
                     self._connected,
                     self._config.redis_url.split("@")[-1] if "@" in self._config.redis_url else
                     "configured")

    def _try_connect(self) -> bool:
        """Attempt to connect to Redis and register Lua scripts."""
        try:
            import redis as redis_lib
            self._redis = redis_lib.from_url(
                normalize_redis_url(self._config.redis_url),
                socket_connect_timeout=self._config.connection_timeout_seconds,
                socket_timeout=self._config.socket_timeout_seconds,
                decode_responses=False,
            )
            self._redis.ping()
            self._consume_script = self._redis.register_script(TOKEN_BUCKET_LUA)
            self._status_script = self._redis.register_script(STATUS_LUA)
            self._window_script = self._redis.register_script(WINDOW_COUNT_LUA)
            self._connected = True
            self._reconnect_attempts = 0
            logger.info("RedisRateBackend connected to Redis")
            return True
        except Exception as exc:
            logger.warning("Redis connection failed: %s", exc)
            self._redis = None
            self._connected = False
            self._reconnect_attempts += 1
            self._last_reconnect_attempt = time.time()
            return False

    def _maybe_reconnect(self) -> bool:
        """Attempt reconnection if enough time has passed."""
        if self._connected:
            return True
        if not self._config.redis_url:
            return False
        if self._reconnect_attempts >= self._config.max_reconnect_attempts:
            return False

        elapsed = time.time() - self._last_reconnect_attempt
        backoff = min(self._config.reconnect_interval_seconds * (2 ** min(self._reconnect_attempts, 5)), 300)
        if elapsed < backoff:
            return False

        logger.info("Attempting Redis reconnection (attempt %d)", self._reconnect_attempts + 1)
        return self._try_connect()

    def consume(
        self,
        client_id: str,
        group: str,
        max_tokens: float,
        refill_rate: float,
    ) -> RateBucketState:
        """
        Consume a token from the rate limit bucket.

        Uses Redis Lua script for atomic operation, falls back to in-memory.
        """
        key = f"{self._config.key_prefix}:{group}:{client_id}"
        now = time.time()

        self._maybe_reconnect()

        if self._connected and self._consume_script:
            try:
                result = self._consume_script(
                    keys=[key],
                    args=[max_tokens, refill_rate, now],
                )
                self._total_redis_ops += 1
                allowed = int(result[0]) == 1
                remaining = int(result[1])
                total_req = int(result[2])
                total_ok = int(result[3])
                total_rej = int(result[4])

                # Also record sliding window
                window_key = f"{self._config.key_prefix}:window:{group}:{client_id}"
                if allowed:
                    try:
                        self._redis.zadd(window_key, {str(now): now})
                        self._redis.expire(window_key, 120)
                    except Exception as _zadd_exc:
                        logger.warning("Redis sliding window zadd failed: %s", _zadd_exc)

                window_count = 0
                try:
                    window_count = self._redis.zcount(window_key, now - 60, "+inf")
                except Exception as _zcount_exc:
                    logger.debug("Redis window count read failed: %s", _zcount_exc)

                return RateBucketState(
                    allowed=allowed,
                    remaining=remaining,
                    total_requests=total_req,
                    total_allowed=total_ok,
                    total_rejected=total_rej,
                    backend="redis",
                    window_requests=window_count,
                )
            except Exception as exc:
                logger.warning("Redis consume failed, falling back: %s", exc)
                self._connected = False
                self._last_reconnect_attempt = time.time()

        # In-memory fallback
        return self._memory_consume(key, max_tokens, refill_rate, now, group, client_id)

    def _memory_consume(
        self,
        key: str,
        max_tokens: float,
        refill_rate: float,
        now: float,
        group: str,
        client_id: str,
    ) -> RateBucketState:
        """In-memory token bucket consume (fallback)."""
        self._total_fallback_ops += 1
        with self._lock:
            bucket = self._memory_buckets.get(key)
            if not bucket:
                bucket = {
                    "tokens": max_tokens,
                    "last_refill": now,
                    "total_req": 0,
                    "total_ok": 0,
                    "total_rej": 0,
                    "window": [],
                }
                self._memory_buckets[key] = bucket

            # Refill
            elapsed = now - bucket["last_refill"]
            bucket["tokens"] = min(max_tokens, bucket["tokens"] + elapsed * refill_rate)
            bucket["last_refill"] = now
            bucket["total_req"] += 1

            # Clean window
            cutoff = now - 60.0
            bucket["window"] = [t for t in bucket["window"] if t > cutoff]

            allowed = bucket["tokens"] >= 1.0
            if allowed:
                bucket["tokens"] -= 1.0
                bucket["total_ok"] += 1
                bucket["window"].append(now)
            else:
                bucket["total_rej"] += 1

            return RateBucketState(
                allowed=allowed,
                remaining=int(bucket["tokens"]),
                total_requests=int(bucket["total_req"]),
                total_allowed=int(bucket["total_ok"]),
                total_rejected=int(bucket["total_rej"]),
                backend="memory",
                window_requests=len(bucket["window"]),
            )

    def get_status(
        self,
        client_id: str,
        group: str,
        max_tokens: float,
        refill_rate: float,
    ) -> RateBucketState:
        """Read-only status check (does not consume a token)."""
        key = f"{self._config.key_prefix}:{group}:{client_id}"
        now = time.time()

        if self._connected and self._status_script:
            try:
                result = self._status_script(
                    keys=[key],
                    args=[max_tokens, refill_rate, now],
                )
                exists = int(result[4]) == 1
                if not exists:
                    return RateBucketState(
                        allowed=True,
                        remaining=int(max_tokens),
                        backend="redis",
                    )
                return RateBucketState(
                    allowed=True,
                    remaining=int(result[0]),
                    total_requests=int(result[1]),
                    total_allowed=int(result[2]),
                    total_rejected=int(result[3]),
                    backend="redis",
                )
            except Exception as _stat_exc:
                logger.debug("Redis status script failed, falling through to memory: %s", _stat_exc)

        # In-memory fallback
        with self._lock:
            bucket = self._memory_buckets.get(key)
            if not bucket:
                return RateBucketState(
                    allowed=True,
                    remaining=int(max_tokens),
                    backend="memory",
                )

            elapsed = now - bucket["last_refill"]
            tokens = min(max_tokens, bucket["tokens"] + elapsed * refill_rate)
            return RateBucketState(
                allowed=True,
                remaining=int(tokens),
                total_requests=int(bucket["total_req"]),
                total_allowed=int(bucket["total_ok"]),
                total_rejected=int(bucket["total_rej"]),
                backend="memory",
                window_requests=len([t for t in bucket["window"] if t > now - 60]),
            )

    def reset(self, client_id: str, group: Optional[str] = None) -> int:
        """Reset rate limit entries for a client."""
        count = 0
        pattern = f"{self._config.key_prefix}:{group or '*'}:{client_id}"

        if self._connected and self._redis:
            try:
                keys = list(self._redis.scan_iter(match=pattern, count=100))
                window_keys = list(self._redis.scan_iter(
                    match=f"{self._config.key_prefix}:window:{group or '*'}:{client_id}",
                    count=100,
                ))
                all_keys = keys + window_keys
                if all_keys:
                    count = self._redis.delete(*all_keys)
            except Exception as _del_exc:
                logger.warning("Redis rate limit reset failed for pattern %s: %s", pattern, _del_exc)

        # Also clean memory fallback
        with self._lock:
            to_remove = [
                k for k in self._memory_buckets
                if k.endswith(f":{client_id}") and (group is None or f":{group}:" in k)
            ]
            for k in to_remove:
                del self._memory_buckets[k]
            count = max(count, len(to_remove))

        return count

    def get_dashboard(self) -> Dict[str, Any]:
        """Get Redis rate backend dashboard data."""
        total_clients = 0
        total_requests = 0
        total_allowed = 0
        total_rejected = 0

        with self._lock:
            total_clients = len(self._memory_buckets)
            for bucket in self._memory_buckets.values():
                total_requests += int(bucket["total_req"])
                total_allowed += int(bucket["total_ok"])
                total_rejected += int(bucket["total_rej"])

        return {
            "connected": self._connected,
            "backend": "redis" if self._connected else "memory",
            "redis_url_configured": bool(self._config.redis_url),
            "reconnect_attempts": self._reconnect_attempts,
            "total_redis_ops": self._total_redis_ops,
            "total_fallback_ops": self._total_fallback_ops,
            "total_clients": total_clients,
            "total_requests": total_requests,
            "total_allowed": total_allowed,
            "total_rejected": total_rejected,
            "rejection_rate": (
                round(total_rejected / total_requests, 4) if total_requests > 0 else 0.0
            ),
        }

    def to_dict(self) -> Dict[str, Any]:
        return self.get_dashboard()
