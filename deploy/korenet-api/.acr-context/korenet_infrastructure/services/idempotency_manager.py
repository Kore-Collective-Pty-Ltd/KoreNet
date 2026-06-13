"""
Idempotency Key Manager — Round 11 Feature 1.

Payment deduplication using idempotency keys with TTL,
collision detection, and response caching.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional


class KeyStatus(Enum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    CONSUMED = "CONSUMED"


@dataclass
class IdempotencyRecord:
    key: str
    fingerprint: str = ""
    status: KeyStatus = KeyStatus.ACTIVE
    request_hash: str = ""
    cached_response: Optional[Dict[str, Any]] = None
    ttl_seconds: int = 86400
    created_at: str = ""
    expires_at: str = ""
    consumed_at: str = ""
    hit_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "fingerprint": self.fingerprint,
            "status": self.status.value,
            "request_hash": self.request_hash,
            "ttl_seconds": self.ttl_seconds,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "consumed_at": self.consumed_at,
            "hit_count": self.hit_count,
            "has_cached_response": self.cached_response is not None,
        }


class IdempotencyManager:
    """Manages idempotency keys for payment deduplication."""

    def __init__(self, default_ttl: int = 86400) -> None:
        self._keys: Dict[str, IdempotencyRecord] = {}
        self._default_ttl = default_ttl
        self._total_collisions = 0
        self._total_cache_hits = 0
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def _compute_hash(self, payload: Dict[str, Any]) -> str:
        """Compute deterministic hash of request payload."""
        normalized = str(sorted(payload.items()))
        return hashlib.sha256(normalized.encode()).hexdigest()[:16]

    def register_key(
        self,
        key: str,
        payload: Dict[str, Any],
        ttl_seconds: Optional[int] = None,
    ) -> IdempotencyRecord:
        """Register a new idempotency key. Returns existing record if collision."""
        now = datetime.now(timezone.utc)
        ttl = ttl_seconds or self._default_ttl
        request_hash = self._compute_hash(payload)

        if key in self._keys:
            existing = self._keys[key]
            if existing.expires_at:
                exp = datetime.fromisoformat(existing.expires_at)
                if now > exp:
                    existing.status = KeyStatus.EXPIRED
                    del self._keys[key]
                else:
                    if existing.request_hash != request_hash:
                        self._total_collisions += 1
                        raise ValueError(
                            f"Idempotency key '{key}' already exists with different payload"
                        )
                    existing.hit_count += 1
                    self._total_cache_hits += 1
                    return existing

        record = IdempotencyRecord(
            key=key,
            fingerprint=f"FP-{uuid.uuid4().hex[:8]}",
            request_hash=request_hash,
            ttl_seconds=ttl,
            created_at=now.isoformat(),
            expires_at=(now + timedelta(seconds=ttl)).isoformat(),
        )
        self._keys[key] = record
        return record

    def consume_key(self, key: str, response: Dict[str, Any]) -> IdempotencyRecord:
        """Mark key as consumed and cache the response."""
        if key not in self._keys:
            raise ValueError(f"Idempotency key '{key}' not found")
        record = self._keys[key]
        if record.status == KeyStatus.CONSUMED:
            raise ValueError(f"Key '{key}' already consumed")
        record.status = KeyStatus.CONSUMED
        record.cached_response = response
        record.consumed_at = datetime.now(timezone.utc).isoformat()
        return record

    def get_cached_response(self, key: str) -> Optional[Dict[str, Any]]:
        """Get cached response for a consumed key."""
        record = self._keys.get(key)
        if not record:
            return None
        if record.status == KeyStatus.CONSUMED and record.cached_response:
            record.hit_count += 1
            self._total_cache_hits += 1
            return record.cached_response
        return None

    def get_key(self, key: str) -> Optional[IdempotencyRecord]:
        return self._keys.get(key)

    def cleanup_expired(self) -> int:
        """Remove expired keys. Returns count of removed keys."""
        now = datetime.now(timezone.utc)
        expired = [
            k for k, v in self._keys.items()
            if v.expires_at and datetime.fromisoformat(v.expires_at) < now
        ]
        for k in expired:
            self._keys[k].status = KeyStatus.EXPIRED
            del self._keys[k]
        return len(expired)

    def list_keys(self, status: Optional[str] = None) -> List[IdempotencyRecord]:
        keys = list(self._keys.values())
        if status:
            try:
                s = KeyStatus(status)
                keys = [k for k in keys if k.status == s]
            except ValueError:
                pass
        return sorted(keys, key=lambda k: k.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_keys = list(self._keys.values())
        return {
            "total_keys": len(all_keys),
            "active": sum(1 for k in all_keys if k.status == KeyStatus.ACTIVE),
            "consumed": sum(1 for k in all_keys if k.status == KeyStatus.CONSUMED),
            "total_collisions": self._total_collisions,
            "total_cache_hits": self._total_cache_hits,
            "default_ttl": self._default_ttl,
            "initialized_at": self._initialized_at,
        }
