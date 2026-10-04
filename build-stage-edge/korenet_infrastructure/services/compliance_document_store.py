"""Compliance Document Store - Round 21 Feature 8"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import hashlib, uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class ComplianceDocument:
    document_id: str = field(default_factory=lambda: f"CDS-{uuid.uuid4().hex[:10]}")
    tenant_id: str = ""
    document_type: str = "KYC"
    entity_id: str = ""
    filename: str = ""
    content_hash: str = ""
    expiry_date: str = ""
    status: str = "ACTIVE"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"document_id": self.document_id, "tenant_id": self.tenant_id, "document_type": self.document_type, "entity_id": self.entity_id, "filename": self.filename, "content_hash": self.content_hash, "expiry_date": self.expiry_date, "status": self.status, "created_at": self.created_at}

class ComplianceDocumentStore:
    """Manages compliance document store."""
    def __init__(self) -> None:
        self._store: Dict[str, ComplianceDocument] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, tenant_id: str = "", document_type: str = "", entity_id: str = "", filename: str = "", content_hash: str = "", expiry_date: str = "", status: str = "") -> ComplianceDocument:
        item = ComplianceDocument(tenant_id=tenant_id, document_type=document_type, entity_id=entity_id, filename=filename, content_hash=content_hash, expiry_date=expiry_date, status=status)
        self._store[item.document_id] = item
        return item
    def get(self, document_id: str) -> Optional[ComplianceDocument]:
        return self._store.get(document_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[ComplianceDocument]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if i.tenant_id == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
