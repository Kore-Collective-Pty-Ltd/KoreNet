"""Payment Bank Statement Importer - Round 35 Feature 3"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords, ScaffoldSharedDict
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

@dataclass
class StatementImport:
    import_id: str = field(default_factory=lambda: f"BSI-{uuid.uuid4().hex[:10]}")
    source_bank: str = ""
    format_type: str = "MT940"
    total_records: int = 0
    imported_records: int = 0
    failed_records: int = 0
    status: str = "PENDING"
    tenant_id: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"import_id": self.import_id, "source_bank": self.source_bank, "format_type": self.format_type, "total_records": self.total_records, "imported_records": self.imported_records, "failed_records": self.failed_records, "status": self.status, "tenant_id": self.tenant_id, "created_at": self.created_at}

class PaymentBankStatementImporter:
    """Manages payment bank statement importer."""
    def __init__(self) -> None:
        self._store = ScaffoldSharedDict("payment-bank-statement-importer", StatementImport)
        self._initialized_at = datetime.now(timezone.utc).isoformat()
    def create(self, source_bank: str = "", format_type: str = "", total_records: int = 0, imported_records: int = 0, failed_records: int = 0, status: str = "", tenant_id: str = "") -> StatementImport:
        item = StatementImport(source_bank=source_bank, format_type=format_type, total_records=total_records, imported_records=imported_records, failed_records=failed_records, status=status, tenant_id=tenant_id)
        self._store[item.import_id] = item
        return item
    def get(self, import_id: str) -> Optional[StatementImport]:
        return self._store.get(import_id)
    def list_all(self, tenant_id: Optional[str] = None) -> List[StatementImport]:
        items = list(self._store.values())
        if tenant_id: items = [i for i in items if getattr(i, "tenant_id", "") == tenant_id]
        return items
    def get_dashboard(self) -> Dict[str, Any]:
        items = list(self._store.values())
        return {"total": len(items), "initialized_at": self._initialized_at}
