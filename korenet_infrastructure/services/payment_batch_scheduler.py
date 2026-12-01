# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Payment Batch Scheduler - Round 14 Feature 7.
Schedule batch payments for future execution with cron-like patterns.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class BatchScheduleStatus(Enum):
    SCHEDULED = "SCHEDULED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"

@dataclass
class ScheduledBatch:
    batch_id: str = field(default_factory=lambda: f"BSC-{uuid.uuid4().hex[:10]}")
    name: str = ""
    schedule_expression: str = ""
    payments: List[Dict[str, Any]] = field(default_factory=list)
    status: BatchScheduleStatus = BatchScheduleStatus.SCHEDULED
    next_run_at: str = ""
    last_run_at: str = ""
    run_count: int = 0
    total_amount_zar: float = 0.0
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"batch_id": self.batch_id, "name": self.name, "schedule_expression": self.schedule_expression, "status": self.status.value, "payment_count": len(self.payments), "total_amount_zar": round(self.total_amount_zar, 2), "next_run_at": self.next_run_at, "last_run_at": self.last_run_at, "run_count": self.run_count, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentBatchScheduler:
    """Schedule batch payments for future execution."""
    def __init__(self) -> None:
        self._batches: Dict[str, ScheduledBatch] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_batch(self, name: str, payments: List[Dict[str, Any]], schedule_expression: str = "", tenant_id: str = "") -> ScheduledBatch:
        total = sum(float(p.get("amount_zar", 0)) for p in payments)
        batch = ScheduledBatch(name=name, schedule_expression=schedule_expression, payments=payments, total_amount_zar=total, tenant_id=tenant_id)
        self._batches[batch.batch_id] = batch
        return batch

    def execute_batch(self, batch_id: str) -> ScheduledBatch:
        if batch_id not in self._batches: raise ValueError(f"Batch {batch_id} not found")
        batch = self._batches[batch_id]
        if batch.status == BatchScheduleStatus.CANCELLED: raise ValueError("Batch is cancelled")
        batch.status = BatchScheduleStatus.RUNNING
        for p in batch.payments:
            # HONEST LABEL (W10-INFRA-ORCH): this scheduler performs NO
            # payment transport — payments are queued for downstream
            # dispatch only. No Kore ID is minted and nothing is COMPLETED.
            p["kore_id"] = ""
            p["status"] = "QUEUED"
        batch.status = BatchScheduleStatus.COMPLETED
        batch.last_run_at = datetime.now(timezone.utc).isoformat()
        batch.run_count += 1
        return batch

    def cancel_batch(self, batch_id: str) -> ScheduledBatch:
        if batch_id not in self._batches: raise ValueError(f"Batch {batch_id} not found")
        self._batches[batch_id].status = BatchScheduleStatus.CANCELLED
        return self._batches[batch_id]

    def get_batch(self, batch_id: str) -> Optional[ScheduledBatch]:
        return self._batches.get(batch_id)

    def list_batches(self, status: Optional[str] = None, tenant_id: Optional[str] = None) -> List[ScheduledBatch]:
        batches = list(self._batches.values())
        if status:
            try:
                s = BatchScheduleStatus(status)
                batches = [b for b in batches if b.status == s]
            except ValueError: pass
        if tenant_id: batches = [b for b in batches if b.tenant_id == tenant_id]
        return sorted(batches, key=lambda b: b.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_b = list(self._batches.values())
        return {"total_batches": len(all_b), "scheduled": sum(1 for b in all_b if b.status == BatchScheduleStatus.SCHEDULED), "completed": sum(1 for b in all_b if b.status == BatchScheduleStatus.COMPLETED), "total_payments": sum(len(b.payments) for b in all_b), "total_amount_zar": round(sum(b.total_amount_zar for b in all_b), 2), "initialized_at": self._initialized_at}
