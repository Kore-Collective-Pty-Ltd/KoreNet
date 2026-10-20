"""API Sandbox Gateway - Round 32 Feature 4"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class SandboxRequest:
    request_id: str = field(default_factory=lambda: f"ASG-{uuid.uuid4().hex[:10]}")
    endpoint: str = ""
    method: str = "GET"
    request_body: Dict[str, Any] = field(default_factory=dict)
    response_body: Dict[str, Any] = field(default_factory=dict)
    status_code: int = 200
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"request_id": self.request_id, "endpoint": self.endpoint, "method": self.method, "request_body": self.request_body, "response_body": self.response_body, "status_code": self.status_code, "tenant_id": self.tenant_id, "created_at": self.created_at}

class APISandboxGateway:
    """Manages api sandbox gateway."""
    def __init__(self) -> None:
        self._store: Dict[str, SandboxRequest] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, endpoint: str = "", method: str = "", request_body: Optional[Dict] = None, response_body: Optional[Dict] = None, status_code: int = 0, tenant_id: str = "") -> SandboxRequest:
        item = SandboxRequest(endpoint=endpoint, method=method, request_body=request_body or {}, response_body=response_body or {}, status_code=status_code, tenant_id=tenant_id)
        self._store[item.request_id] = item
        return item
    def get(self, request_id: str) -> Optional[SandboxRequest]:
        return self._store.get(request_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[SandboxRequest]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
