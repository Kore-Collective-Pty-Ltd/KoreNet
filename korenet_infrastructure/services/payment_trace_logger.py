"""Payment Trace Logger - Round 32 Feature 7"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class TraceEntry:
    trace_id: str = field(default_factory=lambda: f"PTL-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    span_name: str = ""
    duration_ms: float = 0.0
    status: str = "OK"
    parent_trace_id: str = ""
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"trace_id": self.trace_id, "kore_id": self.kore_id, "span_name": self.span_name, "duration_ms": self.duration_ms, "status": self.status, "parent_trace_id": self.parent_trace_id, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentTraceLogger:
    """Manages payment trace logger."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-trace-logger", TraceEntry)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_id: str = "", span_name: str = "", duration_ms: float = 0.0, status: str = "", parent_trace_id: str = "", tenant_id: str = "") -> TraceEntry:
        item = TraceEntry(kore_id=kore_id, span_name=span_name, duration_ms=duration_ms, status=status, parent_trace_id=parent_trace_id, tenant_id=tenant_id)
        self._store[item.trace_id] = item
        return item
    def get(self, trace_id: str) -> Optional[TraceEntry]:
        return self._store.get(trace_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[TraceEntry]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
