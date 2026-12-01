"""Payment Idempotency Cache - Round 23 Feature 3"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import hashlib, uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class IdempotencyEntry:
    entry_id: str = field(default_factory=lambda: f"PIC-{uuid.uuid4().hex[:10]}")
    idempotency_key: str = ""
    request_hash: str = ""
    response_data: Dict[str, Any] = field(default_factory=dict)
    ttl_seconds: int = 3600
    hit_count: int = 0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"entry_id": self.entry_id, "idempotency_key": self.idempotency_key, "request_hash": self.request_hash, "response_data": self.response_data, "ttl_seconds": self.ttl_seconds, "hit_count": self.hit_count, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentIdempotencyCache:
    """Manages payment idempotency cache."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-idempotency-cache", IdempotencyEntry)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, idempotency_key: str = "", request_hash: str = "", response_data: Optional[Dict] = None, ttl_seconds: int = 0, hit_count: int = 0, tenant_id: str = "") -> IdempotencyEntry:
        item = IdempotencyEntry(idempotency_key=idempotency_key, request_hash=request_hash, response_data=response_data or {}, ttl_seconds=ttl_seconds, hit_count=hit_count, tenant_id=tenant_id)
        self._store[item.entry_id] = item
        return item
    def get(self, entry_id: str) -> Optional[IdempotencyEntry]:
        return self._store.get(entry_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[IdempotencyEntry]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
