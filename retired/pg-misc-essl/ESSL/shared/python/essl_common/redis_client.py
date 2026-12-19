<<<<<<< origin/main
"""Redis client utilities for caching and job status."""

from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis
from essl_common.config import get_settings
from essl_common.logging import get_logger

logger = get_logger("redis")

_redis: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        settings = get_settings()
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
        logger.info("Redis client initialized", url=settings.redis_url)
    return _redis


async def close_redis() -> None:
    global _redis
    if _redis is not None:
        await _redis.close()
        _redis = None


async def check_redis_health() -> bool:
    try:
        r = await get_redis()
        return await r.ping()
    except Exception:
        return False


async def cache_set(key: str, value: Any, ttl: int = 300) -> None:
    r = await get_redis()
    await r.setex(key, ttl, json.dumps(value, default=str))


async def cache_get(key: str) -> Any | None:
    r = await get_redis()
    val = await r.get(key)
    if val is not None:
        return json.loads(val)
    return None


async def set_run_status(run_id: str, status: str, progress: float = 0.0) -> None:
    r = await get_redis()
    await r.hset(f"run:{run_id}", mapping={"status": status, "progress": str(progress)})
    await r.expire(f"run:{run_id}", 86400)


async def get_run_status(run_id: str) -> dict[str, str] | None:
    r = await get_redis()
    data = await r.hgetall(f"run:{run_id}")
    if data:
        return dict(data)
    return None
=======
"""Redis client utilities for caching and job status."""

from __future__ import annotations

import json
from typing import Any

import redis.asyncio as aioredis
from essl_common.config import get_settings
from essl_common.logging import get_logger

logger = get_logger("redis")

_redis: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        settings = get_settings()
        _redis = aioredis.from_url(settings.redis_url, decode_responses=True)
        logger.info("Redis client initialized", url=settings.redis_url)
    return _redis


async def close_redis() -> None:
    global _redis
    if _redis is not None:
        await _redis.close()
        _redis = None


async def check_redis_health() -> bool:
    try:
        r = await get_redis()
        return await r.ping()
    except Exception:
        return False


async def cache_set(key: str, value: Any, ttl: int = 300) -> None:
    r = await get_redis()
    await r.setex(key, ttl, json.dumps(value, default=str))


async def cache_get(key: str) -> Any | None:
    r = await get_redis()
    val = await r.get(key)
    if val is not None:
        return json.loads(val)
    return None


async def set_run_status(run_id: str, status: str, progress: float = 0.0) -> None:
    r = await get_redis()
    await r.hset(f"run:{run_id}", mapping={"status": status, "progress": str(progress)})
    await r.expire(f"run:{run_id}", 86400)


async def get_run_status(run_id: str) -> dict[str, str] | None:
    r = await get_redis()
    data = await r.hgetall(f"run:{run_id}")
    if data:
        return dict(data)
    return None
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
