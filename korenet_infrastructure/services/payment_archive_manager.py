"""
Payment Archive Manager - Round 14 Feature 3.
Automated archival of aged transactions with retrieval.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

class ArchiveStatus(Enum):
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"
    RETRIEVED = "RETRIEVED"
    DELETED = "DELETED"

@dataclass
class ArchivedPayment:
    archive_id: str = field(default_factory=lambda: f"ARC-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    original_data: Dict[str, Any] = field(default_factory=dict)
    status: ArchiveStatus = ArchiveStatus.ARCHIVED
    retention_days: int = 2555
    archived_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: str = ""
    retrieved_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"archive_id": self.archive_id, "kore_id": self.kore_id, "status": self.status.value, "retention_days": self.retention_days, "archived_at": self.archived_at, "expires_at": self.expires_at, "retrieved_at": self.retrieved_at}

class PaymentArchiveManager:
    """Automated archival of aged transactions."""
    def __init__(self, default_retention_days: int = 2555) -> None:
        self._archives: Dict[str, ArchivedPayment] = {}
        self._kore_id_map: Dict[str, str] = {}
        self._default_retention = default_retention_days
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def archive_payment(self, kore_id: str, data: Dict[str, Any], retention_days: Optional[int] = None) -> ArchivedPayment:
        ret = retention_days or self._default_retention
        now = datetime.now(timezone.utc)
        archive = ArchivedPayment(kore_id=kore_id, original_data=data, retention_days=ret, expires_at=(now + timedelta(days=ret)).isoformat())
        self._archives[archive.archive_id] = archive
        self._kore_id_map[kore_id] = archive.archive_id
        return archive

    def retrieve_payment(self, kore_id: str) -> ArchivedPayment:
        archive_id = self._kore_id_map.get(kore_id)
        if not archive_id or archive_id not in self._archives:
            raise ValueError(f"Archived payment {kore_id} not found")
        archive = self._archives[archive_id]
        archive.status = ArchiveStatus.RETRIEVED
        archive.retrieved_at = datetime.now(timezone.utc).isoformat()
        return archive

    def delete_expired(self) -> int:
        now = datetime.now(timezone.utc)
        expired = [aid for aid, a in self._archives.items() if a.expires_at and datetime.fromisoformat(a.expires_at) < now]
        for aid in expired:
            arc = self._archives[aid]
            arc.status = ArchiveStatus.DELETED
            if arc.kore_id in self._kore_id_map: del self._kore_id_map[arc.kore_id]
            del self._archives[aid]
        return len(expired)

    def search_archives(self, kore_id: Optional[str] = None, status: Optional[str] = None, limit: int = 100) -> List[ArchivedPayment]:
        results = list(self._archives.values())
        if kore_id: results = [a for a in results if kore_id in a.kore_id]
        if status:
            try:
                s = ArchiveStatus(status)
                results = [a for a in results if a.status == s]
            except ValueError: pass
        return results[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        all_a = list(self._archives.values())
        return {"total_archived": len(all_a), "active_archives": sum(1 for a in all_a if a.status == ArchiveStatus.ARCHIVED), "retrieved": sum(1 for a in all_a if a.status == ArchiveStatus.RETRIEVED), "default_retention_days": self._default_retention, "initialized_at": self._initialized_at}
