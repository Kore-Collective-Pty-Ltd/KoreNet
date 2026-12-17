"""API Request Deduplicator - Round 25 Feature 4"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import hashlib, uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional

@dataclass
class DeduplicationEntry:
    entry_id: str = field(default_factory=lambda: f"ARD-{uuid.uuid4().hex[:10]}")
    request_hash: str = ""
    endpoint: str = ""
    method: str = "POST"
    hit_count: int = 1
    first_seen_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    ttl_seconds: int = 300
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"entry_id": self.entry_id, "request_hash": self.request_hash, "endpoint": self.endpoint, "method": self.method, "hit_count": self.hit_count, "first_seen_at": self.first_seen_at, "ttl_seconds": self.ttl_seconds, "tenant_id": self.tenant_id, "created_at": self.created_at}

class APIRequestDeduplicator:
    """Manages api request deduplicator.

    TTL is enforced on read: an entry with ttl_seconds > 0 expires
    first_seen_at + ttl_seconds after creation and is evicted lazily on
    access. ttl_seconds == 0 means never expire (dashboard/config entries).
    """
    def __init__(self) -> None:
        self._store: Dict[str, DeduplicationEntry] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def _is_expired(self, item: DeduplicationEntry) -> bool:
        if not item.ttl_seconds or item.ttl_seconds <= 0:
            return False
        try:
            first_seen = datetime.fromisoformat(item.first_seen_at)
        except (TypeError, ValueError):
            return False
        return datetime.now(timezone.utc) - first_seen > timedelta(seconds=item.ttl_seconds)

    def _purge_expired(self) -> None:
        expired = [k for k, v in self._store.items() if self._is_expired(v)]
        for k in expired:
            del self._store[k]

    def create(self, request_hash: str = "", endpoint: str = "", method: str = "", hit_count: int = 0, first_seen_at: str = "", ttl_seconds: int = 0, tenant_id: str = "") -> DeduplicationEntry:
        self._purge_expired()
        item = DeduplicationEntry(request_hash=request_hash, endpoint=endpoint, method=method, hit_count=hit_count, first_seen_at=first_seen_at, ttl_seconds=ttl_seconds, tenant_id=tenant_id)
        self._store[item.entry_id] = item
        return item
    def get(self, entry_id: str) -> Optional[DeduplicationEntry]:
        self._purge_expired()
        return self._store.get(entry_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[DeduplicationEntry]:
        self._purge_expired()
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        self._purge_expired()
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
