"""
API Response Cache - Round 14 Feature 4.
Intelligent response caching with TTL and invalidation.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import hashlib, uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

@dataclass
class CacheEntry:
    cache_key: str = ""
    endpoint: str = ""
    response_data: Any = None
    ttl_seconds: int = 300
    hit_count: int = 0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: str = ""
    def is_expired(self) -> bool:
        if not self.expires_at: return True
        return datetime.now(timezone.utc) > datetime.fromisoformat(self.expires_at)
    def to_dict(self) -> Dict[str, Any]:
        return {"cache_key": self.cache_key, "endpoint": self.endpoint, "ttl_seconds": self.ttl_seconds, "hit_count": self.hit_count, "expired": self.is_expired(), "created_at": self.created_at, "expires_at": self.expires_at}

class APIResponseCache:
    """Intelligent response caching with TTL and invalidation."""
    def __init__(self, default_ttl: int = 300) -> None:
        self._cache: Dict[str, CacheEntry] = {}
        self._default_ttl = default_ttl
        self._hits = 0
        self._misses = 0
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def _make_key(self, endpoint: str, params: Optional[Dict[str, str]] = None) -> str:
        data = endpoint + (str(sorted(params.items())) if params else "")
        return hashlib.sha256(data.encode()).hexdigest()[:16]

    def get(self, endpoint: str, params: Optional[Dict[str, str]] = None) -> Optional[Any]:
        key = self._make_key(endpoint, params)
        entry = self._cache.get(key)
        if not entry or entry.is_expired():
            self._misses += 1
            if entry and entry.is_expired(): del self._cache[key]
            return None
        entry.hit_count += 1
        self._hits += 1
        return entry.response_data

    def set(self, endpoint: str, response_data: Any, params: Optional[Dict[str, str]] = None, ttl_seconds: Optional[int] = None) -> CacheEntry:
        key = self._make_key(endpoint, params)
        ttl = ttl_seconds or self._default_ttl
        now = datetime.now(timezone.utc)
        entry = CacheEntry(cache_key=key, endpoint=endpoint, response_data=response_data, ttl_seconds=ttl, expires_at=(now + timedelta(seconds=ttl)).isoformat())
        self._cache[key] = entry
        return entry

    def invalidate(self, endpoint: str, params: Optional[Dict[str, str]] = None) -> bool:
        key = self._make_key(endpoint, params)
        if key in self._cache:
            del self._cache[key]
            return True
        return False

    def invalidate_pattern(self, pattern: str) -> int:
        to_delete = [k for k, v in self._cache.items() if pattern in v.endpoint]
        for k in to_delete: del self._cache[k]
        return len(to_delete)

    def clear(self) -> int:
        count = len(self._cache)
        self._cache.clear()
        return count

    def cleanup_expired(self) -> int:
        expired = [k for k, v in self._cache.items() if v.is_expired()]
        for k in expired: del self._cache[k]
        return len(expired)

    def get_dashboard(self) -> Dict[str, Any]:
        total = self._hits + self._misses
        return {"total_entries": len(self._cache), "total_hits": self._hits, "total_misses": self._misses, "hit_rate": round(self._hits / max(total, 1) * 100, 2), "default_ttl": self._default_ttl, "initialized_at": self._initialized_at}
