# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
"""Payment Bulk Status Checker - Round 35 Feature 1"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class BulkStatusCheck:
    check_id: str = field(default_factory=lambda: f"BSC-{uuid.uuid4().hex[:10]}")
    kore_ids: List[str] = field(default_factory=list)
    total_checked: int = 0
    settled: int = 0
    pending: int = 0
    failed: int = 0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"check_id": self.check_id, "kore_ids": self.kore_ids, "total_checked": self.total_checked, "settled": self.settled, "pending": self.pending, "failed": self.failed, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentBulkStatusChecker:
    """Manages payment bulk status checker."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-bulk-status-checker", BulkStatusCheck)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, kore_ids: Optional[List] = None, total_checked: int = 0, settled: int = 0, pending: int = 0, failed: int = 0, tenant_id: str = "") -> BulkStatusCheck:
        item = BulkStatusCheck(kore_ids=kore_ids or [], total_checked=total_checked, settled=settled, pending=pending, failed=failed, tenant_id=tenant_id)
        self._store[item.check_id] = item
        return item
    def get(self, check_id: str) -> Optional[BulkStatusCheck]:
        return self._store.get(check_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[BulkStatusCheck]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
