"""
Bulk Payment Importer - Round 12 Feature 1.
CSV/JSON batch import with validation, preview, and execution.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import csv, io, json, uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class ImportStatus(Enum):
    PENDING = "PENDING"
    VALIDATING = "VALIDATING"
    VALIDATED = "VALIDATED"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

class ImportFormat(Enum):
    CSV = "CSV"
    JSON = "JSON"

@dataclass
class ImportRow:
    row_number: int = 0
    sender_bic: str = ""
    receiver_bic: str = ""
    amount_zar: float = 0.0
    reference: str = ""
    beneficiary_name: str = ""
    valid: bool = True
    errors: List[str] = field(default_factory=list)
    kore_id: str = ""
    status: str = "PENDING"
    def to_dict(self) -> Dict[str, Any]:
        return {"row_number": self.row_number, "sender_bic": self.sender_bic, "receiver_bic": self.receiver_bic, "amount_zar": self.amount_zar, "reference": self.reference, "beneficiary_name": self.beneficiary_name, "valid": self.valid, "errors": self.errors, "kore_id": self.kore_id, "status": self.status}

@dataclass
class ImportBatch:
    batch_id: str = field(default_factory=lambda: f"IMP-{uuid.uuid4().hex[:10]}")
    status: ImportStatus = ImportStatus.PENDING
    format_type: ImportFormat = ImportFormat.CSV
    rows: List[ImportRow] = field(default_factory=list)
    total_rows: int = 0
    valid_rows: int = 0
    invalid_rows: int = 0
    total_amount_zar: float = 0.0
    tenant_id: str = ""
    created_by: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""
    def to_dict(self) -> Dict[str, Any]:
        return {"batch_id": self.batch_id, "status": self.status.value, "format": self.format_type.value, "total_rows": self.total_rows, "valid_rows": self.valid_rows, "invalid_rows": self.invalid_rows, "total_amount_zar": round(self.total_amount_zar, 2), "tenant_id": self.tenant_id, "created_by": self.created_by, "created_at": self.created_at, "completed_at": self.completed_at}

class BulkPaymentImporter:
    """CSV/JSON batch payment import with validation."""
    def __init__(self) -> None:
        self._batches: Dict[str, ImportBatch] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_batch(self, data: str, format_type: str = "CSV", tenant_id: str = "", created_by: str = "") -> ImportBatch:
        fmt = ImportFormat(format_type)
        batch = ImportBatch(format_type=fmt, tenant_id=tenant_id, created_by=created_by)
        if fmt == ImportFormat.CSV:
            reader = csv.DictReader(io.StringIO(data))
            for i, row in enumerate(reader, 1):
                ir = ImportRow(row_number=i, sender_bic=row.get("sender_bic", ""), receiver_bic=row.get("receiver_bic", ""), beneficiary_name=row.get("beneficiary_name", ""), reference=row.get("reference", ""))
                try:
                    ir.amount_zar = float(row.get("amount_zar", 0))
                except (ValueError, TypeError):
                    ir.valid = False
                    ir.errors.append("Invalid amount")
                batch.rows.append(ir)
        else:
            records = json.loads(data) if isinstance(data, str) else data
            for i, row in enumerate(records, 1):
                ir = ImportRow(row_number=i, sender_bic=row.get("sender_bic", ""), receiver_bic=row.get("receiver_bic", ""), amount_zar=float(row.get("amount_zar", 0)), beneficiary_name=row.get("beneficiary_name", ""), reference=row.get("reference", ""))
                batch.rows.append(ir)
        batch.total_rows = len(batch.rows)
        self._batches[batch.batch_id] = batch
        return batch

    def validate_batch(self, batch_id: str) -> ImportBatch:
        if batch_id not in self._batches: raise ValueError(f"Batch {batch_id} not found")
        batch = self._batches[batch_id]
        batch.status = ImportStatus.VALIDATING
        for row in batch.rows:
            if not row.sender_bic:
                row.valid = False
                row.errors.append("Missing sender_bic")
            if not row.receiver_bic:
                row.valid = False
                row.errors.append("Missing receiver_bic")
            if row.amount_zar <= 0:
                row.valid = False
                row.errors.append("Amount must be positive")
        batch.valid_rows = sum(1 for r in batch.rows if r.valid)
        batch.invalid_rows = batch.total_rows - batch.valid_rows
        batch.total_amount_zar = sum(r.amount_zar for r in batch.rows if r.valid)
        batch.status = ImportStatus.VALIDATED
        return batch

    def execute_batch(self, batch_id: str) -> ImportBatch:
        if batch_id not in self._batches: raise ValueError(f"Batch {batch_id} not found")
        batch = self._batches[batch_id]
        if batch.status != ImportStatus.VALIDATED: raise ValueError("Batch must be validated first")
        batch.status = ImportStatus.EXECUTING
        for row in batch.rows:
            if row.valid:
                # HONEST LABEL (W10-INFRA-ORCH): this module performs NO
                # payment transport — rows are accepted into the import
                # batch only. They must NOT be marked COMPLETED (implies a
                # settled payment) and no Kore ID is minted (none exists).
                # Dispatch happens downstream via the rail/clearing layers,
                # which carry their own PaymentGuard claims.
                row.kore_id = ""
                row.status = "IMPORTED"
            else:
                row.status = "SKIPPED"
        batch.status = ImportStatus.COMPLETED
        batch.completed_at = datetime.now(timezone.utc).isoformat()
        return batch

    def get_batch(self, batch_id: str) -> Optional[ImportBatch]:
        return self._batches.get(batch_id)

    def list_batches(self, tenant_id: Optional[str] = None) -> List[ImportBatch]:
        batches = list(self._batches.values())
        if tenant_id: batches = [b for b in batches if b.tenant_id == tenant_id]
        return sorted(batches, key=lambda b: b.created_at, reverse=True)

    def get_dashboard(self) -> Dict[str, Any]:
        all_b = list(self._batches.values())
        return {"total_batches": len(all_b), "completed": sum(1 for b in all_b if b.status == ImportStatus.COMPLETED), "total_rows_processed": sum(b.total_rows for b in all_b), "total_amount_zar": round(sum(b.total_amount_zar for b in all_b if b.status == ImportStatus.COMPLETED), 2), "initialized_at": self._initialized_at}
