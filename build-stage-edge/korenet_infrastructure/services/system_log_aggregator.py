"""System Log Aggregator - Round 35 Feature 8"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class LogEntry:
    log_id: str = field(default_factory=lambda: f"SLA-{uuid.uuid4().hex[:10]}")
    level: str = "INFO"
    source: str = ""
    message: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"log_id": self.log_id, "level": self.level, "source": self.source, "message": self.message, "metadata": self.metadata, "tenant_id": self.tenant_id, "created_at": self.created_at}

class SystemLogAggregator:
    """Manages system log aggregator."""
    def __init__(self) -> None:
        self._store: Dict[str, LogEntry] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, level: str = "", source: str = "", message: str = "", metadata: Optional[Dict] = None, tenant_id: str = "") -> LogEntry:
        item = LogEntry(level=level, source=source, message=message, metadata=metadata or {}, tenant_id=tenant_id)
        self._store[item.log_id] = item
        return item
    def get(self, log_id: str) -> Optional[LogEntry]:
        return self._store.get(log_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[LogEntry]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
