"""
Transaction Archival Engine - Round 16 Feature 3.
Automated archival with compliance retention policies.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

class RetentionPolicy(Enum):
    SA_FIC_5_YEAR = "SA_FIC_5_YEAR"
    SA_SARB_7_YEAR = "SA_SARB_7_YEAR"
    EU_GDPR_6_YEAR = "EU_GDPR_6_YEAR"
    CUSTOM = "CUSTOM"

class ArchivalStatus(Enum):
    LIVE = "LIVE"
    ARCHIVING = "ARCHIVING"
    ARCHIVED = "ARCHIVED"
    RETRIEVING = "RETRIEVING"
    PURGED = "PURGED"

RETENTION_DAYS = {RetentionPolicy.SA_FIC_5_YEAR: 1825, RetentionPolicy.SA_SARB_7_YEAR: 2555, RetentionPolicy.EU_GDPR_6_YEAR: 2190, RetentionPolicy.CUSTOM: 365}

@dataclass
class ArchivalRecord:
    record_id: str = field(default_factory=lambda: f"TAR-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    policy: RetentionPolicy = RetentionPolicy.SA_SARB_7_YEAR
    status: ArchivalStatus = ArchivalStatus.ARCHIVED
    retention_days: int = 2555
    archived_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    purge_at: str = ""
    retrieved_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"record_id": self.record_id, "kore_id": self.kore_id, "policy": self.policy.value, "status": self.status.value, "retention_days": self.retention_days, "archived_at": self.archived_at, "purge_at": self.purge_at}

class TransactionArchivalEngine:
    """Automated archival with compliance retention."""
    def __init__(self, default_policy: str = "SA_SARB_7_YEAR") -> None:
        self._records: Dict[str, ArchivalRecord] = {}
        self._kore_map: Dict[str, str] = {}
        self._default_policy = RetentionPolicy(default_policy)
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def archive(self, kore_id: str, data: Dict[str, Any], policy: Optional[str] = None) -> ArchivalRecord:
        pol = RetentionPolicy(policy) if policy else self._default_policy
        days = RETENTION_DAYS[pol]
        now = datetime.now(timezone.utc)
        record = ArchivalRecord(kore_id=kore_id, data=data, policy=pol, retention_days=days, purge_at=(now + timedelta(days=days)).isoformat())
        self._records[record.record_id] = record
        self._kore_map[kore_id] = record.record_id
        return record

    def retrieve(self, kore_id: str) -> ArchivalRecord:
        record_id = self._kore_map.get(kore_id)
        if not record_id or record_id not in self._records: raise ValueError(f"Record for {kore_id} not found")
        record = self._records[record_id]
        record.status = ArchivalStatus.RETRIEVING
        record.retrieved_at = datetime.now(timezone.utc).isoformat()
        return record

    def purge_expired(self) -> int:
        now = datetime.now(timezone.utc)
        to_purge = [rid for rid, r in self._records.items() if r.purge_at and datetime.fromisoformat(r.purge_at) < now]
        for rid in to_purge:
            r = self._records[rid]
            r.status = ArchivalStatus.PURGED
            if r.kore_id in self._kore_map: del self._kore_map[r.kore_id]
            del self._records[rid]
        return len(to_purge)

    def list_records(self, policy: Optional[str] = None, status: Optional[str] = None, limit: int = 100) -> List[ArchivalRecord]:
        records = list(self._records.values())
        if policy:
            try:
                p = RetentionPolicy(policy)
                records = [r for r in records if r.policy == p]
            except ValueError: pass
        if status:
            try:
                s = ArchivalStatus(status)
                records = [r for r in records if r.status == s]
            except ValueError: pass
        return records[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        all_r = list(self._records.values())
        return {"total_records": len(all_r), "archived": sum(1 for r in all_r if r.status == ArchivalStatus.ARCHIVED), "default_policy": self._default_policy.value, "initialized_at": self._initialized_at}
