"""
Payment Retry Orchestrator - Round 16 Feature 7.
Intelligent retry logic with backoff and rail failover.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class RetryStatus(Enum):
    QUEUED = "QUEUED"
    RETRYING = "RETRYING"
    SUCCEEDED = "SUCCEEDED"
    EXHAUSTED = "EXHAUSTED"
    FAILED_OVER = "FAILED_OVER"

@dataclass
class RetryRecord:
    record_id: str = field(default_factory=lambda: f"RTR-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    original_rail: str = ""
    current_rail: str = ""
    attempt_count: int = 0
    max_attempts: int = 5
    status: RetryStatus = RetryStatus.QUEUED
    last_error: str = ""
    next_retry_at: str = ""
    failover_rails: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    resolved_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"record_id": self.record_id, "kore_id": self.kore_id, "original_rail": self.original_rail, "current_rail": self.current_rail, "attempt_count": self.attempt_count, "max_attempts": self.max_attempts, "status": self.status.value, "last_error": self.last_error, "failover_rails": self.failover_rails, "created_at": self.created_at}

class PaymentRetryOrchestrator:
    """Intelligent retry with backoff and rail failover."""
    def __init__(self, default_max_attempts: int = 5) -> None:
        self._records: Dict[str, RetryRecord] = {}
        self._default_max = default_max_attempts
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def queue_retry(self, kore_id: str, rail: str, error: str = "", failover_rails: Optional[List[str]] = None, max_attempts: Optional[int] = None) -> RetryRecord:
        record = RetryRecord(kore_id=kore_id, original_rail=rail, current_rail=rail, last_error=error, max_attempts=max_attempts or self._default_max, failover_rails=failover_rails or [])
        self._records[record.record_id] = record
        return record

    def execute_retry(self, record_id: str) -> RetryRecord:
        if record_id not in self._records: raise ValueError(f"Record {record_id} not found")
        record = self._records[record_id]
        record.attempt_count += 1
        record.status = RetryStatus.RETRYING
        if record.attempt_count >= record.max_attempts:
            if record.failover_rails:
                rail_idx = (record.attempt_count - record.max_attempts) % len(record.failover_rails)
                record.current_rail = record.failover_rails[rail_idx]
                record.status = RetryStatus.FAILED_OVER
            else:
                record.status = RetryStatus.EXHAUSTED
                record.resolved_at = datetime.now(timezone.utc).isoformat()
        return record

    def mark_succeeded(self, record_id: str) -> RetryRecord:
        if record_id not in self._records: raise ValueError(f"Record {record_id} not found")
        record = self._records[record_id]
        record.status = RetryStatus.SUCCEEDED
        record.resolved_at = datetime.now(timezone.utc).isoformat()
        return record

    def get_record(self, record_id: str) -> Optional[RetryRecord]:
        return self._records.get(record_id)

    def list_records(self, status: Optional[str] = None) -> List[RetryRecord]:
        records = list(self._records.values())
        if status:
            try:
                s = RetryStatus(status)
                records = [r for r in records if r.status == s]
            except ValueError: pass
        return sorted(records, key=lambda r: r.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_r = list(self._records.values())
        return {"total_records": len(all_r), "queued": sum(1 for r in all_r if r.status == RetryStatus.QUEUED), "succeeded": sum(1 for r in all_r if r.status == RetryStatus.SUCCEEDED), "exhausted": sum(1 for r in all_r if r.status == RetryStatus.EXHAUSTED), "failed_over": sum(1 for r in all_r if r.status == RetryStatus.FAILED_OVER), "total_attempts": sum(r.attempt_count for r in all_r), "initialized_at": self._initialized_at}
