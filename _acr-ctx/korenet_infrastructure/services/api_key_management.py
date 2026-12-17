"""
API Key Management - Round 16 Feature 2.
Tenant API key lifecycle with scope/permission controls.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import hashlib, secrets, uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

class KeyStatus(Enum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"
    ROTATED = "ROTATED"

class KeyScope(Enum):
    READ = "READ"
    WRITE = "WRITE"
    ADMIN = "ADMIN"
    PAYMENT_SUBMIT = "PAYMENT_SUBMIT"
    PAYMENT_READ = "PAYMENT_READ"
    WEBHOOK_MANAGE = "WEBHOOK_MANAGE"

@dataclass
class APIKey:
    key_id: str = field(default_factory=lambda: f"AKY-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    name: str = ""
    key_prefix: str = ""
    key_hash: str = ""
    scopes: List[KeyScope] = field(default_factory=list)
    status: KeyStatus = KeyStatus.ACTIVE
    rate_limit: int = 1000
    expires_at: str = ""
    last_used_at: str = ""
    usage_count: int = 0
    created_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    revoked_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"key_id": self.key_id, "tenant_id": self.tenant_id, "name": self.name, "key_prefix": self.key_prefix, "scopes": [s.value for s in self.scopes], "status": self.status.value, "rate_limit": self.rate_limit, "usage_count": self.usage_count, "expires_at": self.expires_at, "last_used_at": self.last_used_at, "created_at": self.created_at}

class APIKeyManager:
    """Tenant API key lifecycle management."""
    def __init__(self) -> None:
        self._keys: Dict[str, APIKey] = {}
        self._hash_map: Dict[str, str] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_key(self, tenant_id: str, name: str = "", scopes: Optional[List[str]] = None, rate_limit: int = 1000, expires_days: int = 365, created_by: str = "") -> tuple:
        raw_key = f"kn_{secrets.token_hex(24)}"
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        parsed_scopes = [KeyScope(s) for s in (scopes or ["READ"])]
        now = datetime.now(timezone.utc)
        api_key = APIKey(tenant_id=tenant_id, name=name or f"key-{uuid.uuid4().hex[:6]}", key_prefix=raw_key[:10], key_hash=key_hash, scopes=parsed_scopes, rate_limit=rate_limit, expires_at=(now + timedelta(days=expires_days)).isoformat(), created_by=created_by)
        self._keys[api_key.key_id] = api_key
        self._hash_map[key_hash] = api_key.key_id
        return api_key, raw_key

    def validate_key(self, raw_key: str) -> Optional[APIKey]:
        key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
        key_id = self._hash_map.get(key_hash)
        if not key_id or key_id not in self._keys: return None
        api_key = self._keys[key_id]
        if api_key.status != KeyStatus.ACTIVE: return None
        if api_key.expires_at:
            if datetime.fromisoformat(api_key.expires_at) < datetime.now(timezone.utc):
                api_key.status = KeyStatus.EXPIRED
                return None
        api_key.usage_count += 1
        api_key.last_used_at = datetime.now(timezone.utc).isoformat()
        return api_key

    def revoke_key(self, key_id: str) -> APIKey:
        if key_id not in self._keys: raise ValueError(f"Key {key_id} not found")
        api_key = self._keys[key_id]
        api_key.status = KeyStatus.REVOKED
        api_key.revoked_at = datetime.now(timezone.utc).isoformat()
        return api_key

    def rotate_key(self, key_id: str) -> tuple:
        if key_id not in self._keys: raise ValueError(f"Key {key_id} not found")
        old_key = self._keys[key_id]
        old_key.status = KeyStatus.ROTATED
        new_key, raw = self.create_key(tenant_id=old_key.tenant_id, name=old_key.name, scopes=[s.value for s in old_key.scopes], rate_limit=old_key.rate_limit)
        return new_key, raw

    def get_key(self, key_id: str) -> Optional[APIKey]:
        return self._keys.get(key_id)

    def list_keys(self, tenant_id: Optional[str] = None, status: Optional[str] = None) -> List[APIKey]:
        keys = list(self._keys.values())
        if tenant_id: keys = [k for k in keys if k.tenant_id == tenant_id]
        if status:
            try:
                s = KeyStatus(status)
                keys = [k for k in keys if k.status == s]
            except ValueError: pass
        return sorted(keys, key=lambda k: k.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_k = list(self._keys.values())
        return {"total_keys": len(all_k), "active": sum(1 for k in all_k if k.status == KeyStatus.ACTIVE), "revoked": sum(1 for k in all_k if k.status == KeyStatus.REVOKED), "expired": sum(1 for k in all_k if k.status == KeyStatus.EXPIRED), "total_usage": sum(k.usage_count for k in all_k), "initialized_at": self._initialized_at}
