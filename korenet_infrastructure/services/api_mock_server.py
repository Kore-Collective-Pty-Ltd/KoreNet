"""API Mock Server - Round 27 Feature 4"""
from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class MockEndpoint:
    mock_id: str = field(default_factory=lambda: f"MCK-{uuid.uuid4().hex[:10]}")
    path: str = ""
    method: str = "GET"
    response_status: int = 200
    response_body: Dict[str, Any] = field(default_factory=dict)
    delay_ms: int = 0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"mock_id": self.mock_id, "path": self.path, "method": self.method, "response_status": self.response_status, "response_body": self.response_body, "delay_ms": self.delay_ms, "tenant_id": self.tenant_id, "created_at": self.created_at}

class APIMockServer:
    """Manages api mock server."""
    def __init__(self) -> None:
        self._store: Dict[str, MockEndpoint] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, path: str = "", method: str = "", response_status: int = 0, response_body: Optional[Dict] = None, delay_ms: int = 0, tenant_id: str = "") -> MockEndpoint:
        item = MockEndpoint(path=path, method=method, response_status=response_status, response_body=response_body or {}, delay_ms=delay_ms, tenant_id=tenant_id)
        self._store[item.mock_id] = item
        return item
    def get(self, mock_id: str) -> Optional[MockEndpoint]:
        return self._store.get(mock_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[MockEndpoint]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
